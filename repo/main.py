import os
import logging
from typing import List, Dict, Any
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import aiofiles

from database import (
    get_db, init_db, Meeting, Participant, AudioRecord, Transcript,
    PipelineConflict, RelocationPlan, MeetingMinutes, PipelineData,
    GeologicalLayer, DiarizationResult
)
from schemas import (
    MeetingCreate, MeetingUpdate, MeetingResponse, MeetingFullResponse,
    ParticipantCreate, ParticipantResponse,
    AudioRecordResponse, TranscriptResponse,
    PipelineConflictCreate, PipelineConflictResponse,
    RelocationPlanCreate, RelocationPlanResponse,
    MeetingMinutesCreate, MeetingMinutesResponse,
    PipelineDataCreate, PipelineDataResponse,
    GeologicalLayerCreate, GeologicalLayerResponse,
    ProcessingStatusResponse, EmailRequest
)
from audio_processor import process_meeting_audio, audio_processor
from nlp_processor import process_meeting_transcript, nlp_processor
from email_service import email_service
from config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="城市地下管线迁改协调会议系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
os.makedirs("./static", exist_ok=True)

app.mount("/static", StaticFiles(directory="static"), name="static")

processing_status: Dict[int, Dict[str, Any]] = {}


@app.on_event("startup")
async def startup_event():
    init_db()
    logger.info("Database initialized")
    await audio_processor.load_models()
    await nlp_processor.load_models()
    logger.info("Models loaded")


@app.get("/", response_class=HTMLResponse)
async def root():
    with open("./static/index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/meetings", response_model=List[MeetingResponse])
def get_meetings(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    meetings = db.query(Meeting).offset(skip).limit(limit).all()
    return meetings


@app.post("/api/meetings", response_model=MeetingResponse)
def create_meeting(meeting: MeetingCreate, db: Session = Depends(get_db)):
    db_meeting = Meeting(**meeting.model_dump())
    db.add(db_meeting)
    db.commit()
    db.refresh(db_meeting)
    return db_meeting


@app.get("/api/meetings/{meeting_id}", response_model=MeetingFullResponse)
def get_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@app.put("/api/meetings/{meeting_id}", response_model=MeetingResponse)
def update_meeting(meeting_id: int, meeting: MeetingUpdate, db: Session = Depends(get_db)):
    db_meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not db_meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    for key, value in meeting.model_dump(exclude_unset=True).items():
        setattr(db_meeting, key, value)

    db.commit()
    db.refresh(db_meeting)
    return db_meeting


@app.delete("/api/meetings/{meeting_id}")
def delete_meeting(meeting_id: int, db: Session = Depends(get_db)):
    db_meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not db_meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    db.delete(db_meeting)
    db.commit()
    return {"message": "Meeting deleted successfully"}


@app.post("/api/meetings/{meeting_id}/participants", response_model=ParticipantResponse)
def add_participant(meeting_id: int, participant: ParticipantCreate, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    db_participant = Participant(**participant.model_dump())
    db.add(db_participant)
    db.commit()
    db.refresh(db_participant)
    return db_participant


@app.get("/api/meetings/{meeting_id}/participants", response_model=List[ParticipantResponse])
def get_participants(meeting_id: int, db: Session = Depends(get_db)):
    participants = db.query(Participant).filter(Participant.meeting_id == meeting_id).all()
    return participants


@app.post("/api/meetings/{meeting_id}/upload-audio")
async def upload_audio(meeting_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    file_path = os.path.join(settings.UPLOAD_DIR, f"meeting_{meeting_id}_{datetime.now().timestamp()}_{file.filename}")

    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)

    file_size = os.path.getsize(file_path)

    db_audio = AudioRecord(
        meeting_id=meeting_id,
        file_path=file_path,
        file_name=file.filename,
        file_size=file_size,
        processing_status="uploaded"
    )
    db.add(db_audio)
    db.commit()
    db.refresh(db_audio)

    return {"audio_id": db_audio.id, "file_path": file_path, "message": "Audio uploaded successfully"}


@app.get("/api/meetings/{meeting_id}/audio", response_model=List[AudioRecordResponse])
def get_audio_records(meeting_id: int, db: Session = Depends(get_db)):
    audio_records = db.query(AudioRecord).filter(AudioRecord.meeting_id == meeting_id).all()
    return audio_records


@app.post("/api/meetings/{meeting_id}/process-audio/{audio_id}")
async def process_audio(meeting_id: int, audio_id: int, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    audio_record = db.query(AudioRecord).filter(AudioRecord.id == audio_id).first()

    if not meeting or not audio_record:
        raise HTTPException(status_code=404, detail="Meeting or audio record not found")

    processing_status[meeting_id] = {
        "status": "processing",
        "progress": 10,
        "step": "开始音频处理",
        "message": "正在加载音频文件..."
    }

    try:
        audio_record.processing_status = "processing"
        db.commit()

        processing_status[meeting_id]["progress"] = 20
        processing_status[meeting_id]["step"] = "语音转写"
        processing_status[meeting_id]["message"] = "正在使用Whisper进行语音转写..."

        audio_result = await process_meeting_audio(audio_record.file_path, meeting_id)

        if not audio_result.get("success"):
            raise Exception(audio_result.get("error", "Audio processing failed"))

        processing_status[meeting_id]["progress"] = 50
        processing_status[meeting_id]["step"] = "说话人分离"
        processing_status[meeting_id]["message"] = "正在使用pyannote进行说话人分离..."

        transcript_text = audio_result["transcript"]["text"]
        merged_segments = audio_result["merged_segments"]

        db_transcript = Transcript(
            meeting_id=meeting_id,
            audio_record_id=audio_id,
            content=audio_result["full_text_with_speakers"],
            segments=merged_segments
        )
        db.add(db_transcript)

        diarization_result = audio_result["diarization"]
        db_diarization = DiarizationResult(
            audio_record_id=audio_id,
            result_data=diarization_result,
            speaker_count=diarization_result["speaker_count"]
        )
        db.add(db_diarization)

        processing_status[meeting_id]["progress"] = 70
        processing_status[meeting_id]["step"] = "实体提取"
        processing_status[meeting_id]["message"] = "正在使用spaCy提取桩号、埋深等实体..."

        participants = db.query(Participant).filter(Participant.meeting_id == meeting_id).all()
        speaker_org_map = {}
        for p in participants:
            if p.speaker_id:
                speaker_org_map[p.speaker_id] = p.organization or p.name

        meeting_info = {
            "title": meeting.title,
            "meeting_date": meeting.meeting_date,
            "project_name": meeting.project_name,
            "project_location": meeting.project_location
        }

        processing_status[meeting_id]["progress"] = 80
        processing_status[meeting_id]["step"] = "生成摘要"
        processing_status[meeting_id]["message"] = "正在使用OpenAI生成会议摘要..."

        nlp_result = await process_meeting_transcript(
            transcript_text,
            merged_segments,
            meeting_info,
            speaker_org_map
        )

        processing_status[meeting_id]["progress"] = 90
        processing_status[meeting_id]["step"] = "保存数据"
        processing_status[meeting_id]["message"] = "正在保存冲突点和迁改方案..."

        for conflict_data in nlp_result["pipeline_conflicts"]:
            stake_numbers = conflict_data.get("stake_numbers", [])
            burial_depths = conflict_data.get("burial_depths", [])
            pipeline_types = conflict_data.get("pipeline_types", [])

            db_conflict = PipelineConflict(
                meeting_id=meeting_id,
                description=conflict_data["description"],
                stake_number=stake_numbers[0] if stake_numbers else None,
                burial_depth=burial_depths[0] if burial_depths else None,
                pipeline_type_a=pipeline_types[0] if len(pipeline_types) > 0 else None,
                pipeline_type_b=pipeline_types[1] if len(pipeline_types) > 1 else None,
                organization_a=conflict_data.get("organization"),
                severity="high" if conflict_data["confidence"] > 0.7 else "medium",
                confidence=conflict_data["confidence"],
                extracted_from=f"transcript_segment_{conflict_data.get('timestamp', 0)}"
            )
            db.add(db_conflict)

        summary_data = nlp_result["summary"]
        db_minutes = MeetingMinutes(
            meeting_id=meeting_id,
            summary=summary_data.get("summary"),
            consensus=summary_data.get("consensus"),
            action_items=summary_data.get("action_items"),
            responsibility_matrix=summary_data.get("responsibility_matrix"),
            timeline=summary_data.get("timeline")
        )
        db.add(db_minutes)

        audio_record.processing_status = "completed"
        meeting.status = "processed"
        db.commit()

        processing_status[meeting_id]["progress"] = 100
        processing_status[meeting_id]["status"] = "completed"
        processing_status[meeting_id]["step"] = "完成"
        processing_status[meeting_id]["message"] = "音频处理完成，会议纪要已生成"

        return {
            "message": "Audio processed successfully",
            "transcript_id": db_transcript.id,
            "minutes_id": db_minutes.id,
            "conflicts_count": len(nlp_result["pipeline_conflicts"])
        }

    except Exception as e:
        logger.error(f"Error processing audio: {e}")
        audio_record.processing_status = "failed"
        db.commit()

        processing_status[meeting_id]["status"] = "failed"
        processing_status[meeting_id]["message"] = f"处理失败: {str(e)}"

        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/meetings/{meeting_id}/processing-status", response_model=ProcessingStatusResponse)
def get_processing_status(meeting_id: int):
    status = processing_status.get(meeting_id, {
        "status": "idle",
        "progress": 0,
        "message": "等待处理",
        "step": None
    })
    return status


@app.get("/api/meetings/{meeting_id}/transcripts", response_model=List[TranscriptResponse])
def get_transcripts(meeting_id: int, db: Session = Depends(get_db)):
    transcripts = db.query(Transcript).filter(Transcript.meeting_id == meeting_id).all()
    return transcripts


@app.get("/api/meetings/{meeting_id}/conflicts", response_model=List[PipelineConflictResponse])
def get_conflicts(meeting_id: int, db: Session = Depends(get_db)):
    conflicts = db.query(PipelineConflict).filter(PipelineConflict.meeting_id == meeting_id).all()
    return conflicts


@app.post("/api/meetings/{meeting_id}/conflicts", response_model=PipelineConflictResponse)
def add_conflict(meeting_id: int, conflict: PipelineConflictCreate, db: Session = Depends(get_db)):
    db_conflict = PipelineConflict(**conflict.model_dump())
    db.add(db_conflict)
    db.commit()
    db.refresh(db_conflict)
    return db_conflict


@app.post("/api/meetings/{meeting_id}/plans", response_model=RelocationPlanResponse)
def add_relocation_plan(meeting_id: int, plan: RelocationPlanCreate, db: Session = Depends(get_db)):
    db_plan = RelocationPlan(**plan.model_dump())
    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)
    return db_plan


@app.get("/api/meetings/{meeting_id}/plans", response_model=List[RelocationPlanResponse])
def get_relocation_plans(meeting_id: int, db: Session = Depends(get_db)):
    plans = db.query(RelocationPlan).filter(RelocationPlan.meeting_id == meeting_id).all()
    return plans


@app.get("/api/meetings/{meeting_id}/minutes", response_model=MeetingMinutesResponse)
def get_meeting_minutes(meeting_id: int, db: Session = Depends(get_db)):
    minutes = db.query(MeetingMinutes).filter(MeetingMinutes.meeting_id == meeting_id).first()
    if not minutes:
        raise HTTPException(status_code=404, detail="Meeting minutes not found")
    return minutes


@app.post("/api/meetings/{meeting_id}/send-email")
def send_meeting_minutes_email(meeting_id: int, email_request: EmailRequest, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    minutes = db.query(MeetingMinutes).filter(MeetingMinutes.meeting_id == meeting_id).first()
    conflicts = db.query(PipelineConflict).filter(PipelineConflict.meeting_id == meeting_id).all()
    plans = db.query(RelocationPlan).filter(RelocationPlan.meeting_id == meeting_id).all()

    if not meeting or not minutes:
        raise HTTPException(status_code=404, detail="Meeting or minutes not found")

    meeting_info = {
        "title": meeting.title,
        "meeting_date": meeting.meeting_date.strftime('%Y-%m-%d %H:%M') if meeting.meeting_date else "未指定",
        "location": meeting.location,
        "project_name": meeting.project_name,
    }

    minutes_data = {
        "summary": minutes.summary,
        "consensus": minutes.consensus,
        "action_items": minutes.action_items or [],
        "responsibility_matrix": minutes.responsibility_matrix or {},
        "timeline": minutes.timeline or []
    }

    conflicts_data = [
        {
            "description": c.description,
            "location": c.location,
            "stake_numbers": [c.stake_number] if c.stake_number else []
        }
        for c in conflicts
    ]

    plans_data = [
        {
            "plan_content": p.plan_content,
            "responsible_organization": p.responsible_organization,
            "priority": p.priority
        }
        for p in plans
    ]

    success = email_service.send_meeting_minutes(
        meeting_info=meeting_info,
        minutes_data=minutes_data,
        conflicts=conflicts_data,
        relocation_plans=plans_data,
        participant_emails=email_request.recipient_emails,
        additional_cc=email_request.cc_emails
    )

    if success:
        minutes.emailed = True
        minutes.emailed_at = datetime.now()
        db.commit()
        return {"message": "Email sent successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send email")


@app.get("/api/pipelines", response_model=List[PipelineDataResponse])
def get_pipelines(pipeline_type: str = None, db: Session = Depends(get_db)):
    query = db.query(PipelineData)
    if pipeline_type:
        query = query.filter(PipelineData.pipeline_type == pipeline_type)
    return query.all()


@app.post("/api/pipelines", response_model=PipelineDataResponse)
def create_pipeline(pipeline: PipelineDataCreate, db: Session = Depends(get_db)):
    db_pipeline = PipelineData(**pipeline.model_dump())
    db.add(db_pipeline)
    db.commit()
    db.refresh(db_pipeline)
    return db_pipeline


@app.get("/api/geological-layers", response_model=List[GeologicalLayerResponse])
def get_geological_layers(db: Session = Depends(get_db)):
    return db.query(GeologicalLayer).all()


@app.post("/api/geological-layers", response_model=GeologicalLayerResponse)
def create_geological_layer(layer: GeologicalLayerCreate, db: Session = Depends(get_db)):
    db_layer = GeologicalLayer(**layer.model_dump())
    db.add(db_layer)
    db.commit()
    db.refresh(db_layer)
    return db_layer


@app.get("/api/pipeline-types")
def get_pipeline_types():
    from config import PIPELINE_TYPES
    return PIPELINE_TYPES


@app.get("/api/organization-types")
def get_organization_types():
    from config import ORGANIZATION_TYPES
    return ORGANIZATION_TYPES


@app.post("/api/populate-sample-data")
def populate_sample_data(db: Session = Depends(get_db)):
    sample_pipelines = [
        {
            "pipeline_type": "gas",
            "name": "天然气主管道A段",
            "coordinates": [
                {"x": 0, "y": 0, "z": -1.5},
                {"x": 10, "y": 0, "z": -1.5},
                {"x": 20, "y": 5, "z": -1.5},
                {"x": 30, "y": 10, "z": -1.8}
            ],
            "burial_depth": 1.5,
            "diameter": 0.5,
            "material": "钢管",
            "stake_number": "K1+000",
            "ownership": "燃气公司"
        },
        {
            "pipeline_type": "power",
            "name": "10kV电力电缆B段",
            "coordinates": [
                {"x": 5, "y": -5, "z": -0.8},
                {"x": 15, "y": -5, "z": -0.8},
                {"x": 25, "y": 0, "z": -0.8},
                {"x": 35, "y": 5, "z": -0.8}
            ],
            "burial_depth": 0.8,
            "diameter": 0.15,
            "material": "铠装电缆",
            "stake_number": "K1+050",
            "ownership": "电力公司"
        },
        {
            "pipeline_type": "communication",
            "name": "通信光缆C段",
            "coordinates": [
                {"x": 0, "y": 10, "z": -1.2},
                {"x": 10, "y": 10, "z": -1.2},
                {"x": 20, "y": 15, "z": -1.2},
                {"x": 30, "y": 20, "z": -1.2}
            ],
            "burial_depth": 1.2,
            "diameter": 0.05,
            "material": "光缆",
            "stake_number": "K1+100",
            "ownership": "通信公司"
        },
        {
            "pipeline_type": "water",
            "name": "自来水主管道D段",
            "coordinates": [
                {"x": -10, "y": 0, "z": -2.0},
                {"x": 0, "y": 0, "z": -2.0},
                {"x": 10, "y": -10, "z": -2.0},
                {"x": 20, "y": -15, "z": -2.0}
            ],
            "burial_depth": 2.0,
            "diameter": 0.8,
            "material": "铸铁管",
            "stake_number": "K1+150",
            "ownership": "自来水公司"
        }
    ]

    for pipe_data in sample_pipelines:
        db_pipe = PipelineData(**pipe_data)
        db.add(db_pipe)

    sample_layers = [
        {
            "layer_name": "素填土",
            "layer_type": "fill",
            "depth_from": 0,
            "depth_to": 1.5,
            "color": "#d4a574"
        },
        {
            "layer_name": "粉质黏土",
            "layer_type": "clay",
            "depth_from": 1.5,
            "depth_to": 4.0,
            "color": "#a67c52"
        },
        {
            "layer_name": "圆砾土",
            "layer_type": "gravel",
            "depth_from": 4.0,
            "depth_to": 8.0,
            "color": "#8b7355"
        },
        {
            "layer_name": "中风化岩",
            "layer_type": "rock",
            "depth_from": 8.0,
            "depth_to": 15.0,
            "color": "#696969"
        }
    ]

    for layer_data in sample_layers:
        db_layer = GeologicalLayer(**layer_data)
        db.add(db_layer)

    db.commit()

    return {"message": "Sample data populated successfully", "pipelines": len(sample_pipelines), "layers": len(sample_layers)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
