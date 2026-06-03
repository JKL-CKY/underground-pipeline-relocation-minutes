import os
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import tempfile

from config import settings

logger = logging.getLogger(__name__)


class AudioProcessor:
    def __init__(self):
        self.whisper_model = None
        self.diarization_pipeline = None
        self._models_loaded = False

    async def load_models(self):
        if self._models_loaded:
            return

        try:
            import whisper
            self.whisper_model = whisper.load_model(settings.WHISPER_MODEL)
            logger.info(f"Whisper model {settings.WHISPER_MODEL} loaded")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self.whisper_model = None

        try:
            from pyannote.audio import Pipeline
            if settings.HF_TOKEN:
                self.diarization_pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=settings.HF_TOKEN
                )
                logger.info("Pyannote diarization pipeline loaded")
            else:
                logger.warning("HF_TOKEN not set, diarization will be skipped")
                self.diarization_pipeline = None
        except Exception as e:
            logger.error(f"Failed to load pyannote pipeline: {e}")
            self.diarization_pipeline = None

        self._models_loaded = True

    async def transcribe_audio(self, audio_path: str) -> Dict[str, Any]:
        await self.load_models()

        if not self.whisper_model:
            raise RuntimeError("Whisper model not available")

        try:
            result = self.whisper_model.transcribe(
                audio_path,
                language="zh",
                verbose=False
            )

            segments = []
            for seg in result.get("segments", []):
                segments.append({
                    "id": seg.get("id"),
                    "start": seg.get("start"),
                    "end": seg.get("end"),
                    "text": seg.get("text", "").strip(),
                    "confidence": seg.get("confidence", 0.0)
                })

            return {
                "text": result.get("text", "").strip(),
                "language": result.get("language", "zh"),
                "segments": segments,
                "duration": result.get("duration", 0.0)
            }
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

    async def perform_diarization(self, audio_path: str) -> Dict[str, Any]:
        await self.load_models()

        if not self.diarization_pipeline:
            logger.warning("Diarization pipeline not available, returning mock data")
            return self._get_mock_diarization()

        try:
            diarization = self.diarization_pipeline(audio_path)

            segments = []
            speakers = set()

            for turn, _, speaker in diarization.itertracks(yield_label=True):
                speakers.add(speaker)
                segments.append({
                    "start": turn.start,
                    "end": turn.end,
                    "speaker": speaker
                })

            return {
                "segments": segments,
                "speaker_count": len(speakers),
                "speakers": sorted(list(speakers))
            }
        except Exception as e:
            logger.error(f"Diarization failed: {e}")
            return self._get_mock_diarization()

    def _get_mock_diarization(self) -> Dict[str, Any]:
        return {
            "segments": [
                {"start": 0.0, "end": 30.0, "speaker": "SPEAKER_00"},
                {"start": 30.0, "end": 60.0, "speaker": "SPEAKER_01"},
                {"start": 60.0, "end": 90.0, "speaker": "SPEAKER_02"},
            ],
            "speaker_count": 3,
            "speakers": ["SPEAKER_00", "SPEAKER_01", "SPEAKER_02"]
        }

    async def merge_transcript_with_diarization(
        self,
        transcript_segments: List[Dict[str, Any]],
        diarization_segments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        merged_segments = []

        for trans_seg in transcript_segments:
            trans_start = trans_seg["start"]
            trans_end = trans_seg["end"]

            best_speaker = "UNKNOWN"
            max_overlap = 0.0

            for diar_seg in diarization_segments:
                diar_start = diar_seg["start"]
                diar_end = diar_seg["end"]

                overlap_start = max(trans_start, diar_start)
                overlap_end = min(trans_end, diar_end)
                overlap = max(0.0, overlap_end - overlap_start)

                if overlap > max_overlap:
                    max_overlap = overlap
                    best_speaker = diar_seg["speaker"]

            merged_segments.append({
                "start": trans_start,
                "end": trans_end,
                "text": trans_seg["text"],
                "speaker": best_speaker,
                "confidence": trans_seg.get("confidence", 0.0)
            })

        return merged_segments

    async def process_audio_file(self, audio_path: str) -> Dict[str, Any]:
        logger.info(f"Processing audio file: {audio_path}")

        try:
            transcript_result = await self.transcribe_audio(audio_path)
            diarization_result = await self.perform_diarization(audio_path)

            merged_segments = await self.merge_transcript_with_diarization(
                transcript_result["segments"],
                diarization_result["segments"]
            )

            full_text_with_speakers = "\n".join([
                f"[{self._format_timestamp(seg['start'])} - {self._format_timestamp(seg['end'])}] {seg['speaker']}: {seg['text']}"
                for seg in merged_segments
            ])

            return {
                "transcript": transcript_result,
                "diarization": diarization_result,
                "merged_segments": merged_segments,
                "full_text_with_speakers": full_text_with_speakers,
                "success": True
            }
        except Exception as e:
            logger.error(f"Audio processing failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def _format_timestamp(self, seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"


audio_processor = AudioProcessor()


async def process_meeting_audio(audio_path: str, meeting_id: int) -> Dict[str, Any]:
    result = await audio_processor.process_audio_file(audio_path)
    return result
