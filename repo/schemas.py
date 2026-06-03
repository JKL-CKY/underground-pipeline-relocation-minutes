from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class MeetingBase(BaseModel):
    title: str
    meeting_date: Optional[datetime] = None
    location: Optional[str] = None
    project_name: Optional[str] = None
    project_location: Optional[str] = None


class MeetingCreate(MeetingBase):
    pass


class MeetingUpdate(BaseModel):
    title: Optional[str] = None
    meeting_date: Optional[datetime] = None
    location: Optional[str] = None
    project_name: Optional[str] = None
    project_location: Optional[str] = None
    status: Optional[str] = None


class MeetingResponse(MeetingBase):
    id: int
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ParticipantBase(BaseModel):
    name: str
    organization: Optional[str] = None
    organization_type: Optional[str] = None
    role: Optional[str] = None
    contact_info: Optional[str] = None
    speaker_id: Optional[str] = None


class ParticipantCreate(ParticipantBase):
    meeting_id: int


class ParticipantResponse(ParticipantBase):
    id: int
    meeting_id: int

    class Config:
        from_attributes = True


class AudioRecordBase(BaseModel):
    file_path: str
    file_name: Optional[str] = None
    duration: Optional[float] = None
    file_size: Optional[float] = None


class AudioRecordCreate(AudioRecordBase):
    meeting_id: int


class AudioRecordResponse(AudioRecordBase):
    id: int
    meeting_id: int
    processing_status: str
    created_at: datetime

    class Config:
        from_attributes = True


class TranscriptBase(BaseModel):
    content: str
    language: Optional[str] = "zh"
    segments: Optional[List[Dict[str, Any]]] = None


class TranscriptCreate(TranscriptBase):
    meeting_id: int
    audio_record_id: int


class TranscriptResponse(TranscriptBase):
    id: int
    meeting_id: int
    audio_record_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class PipelineConflictBase(BaseModel):
    description: Optional[str] = None
    location: Optional[str] = None
    stake_number: Optional[str] = None
    burial_depth: Optional[float] = None
    pipeline_type_a: Optional[str] = None
    pipeline_type_b: Optional[str] = None
    organization_a: Optional[str] = None
    organization_b: Optional[str] = None
    conflict_type: Optional[str] = None
    severity: Optional[str] = None
    status: Optional[str] = "identified"
    confidence: Optional[float] = None


class PipelineConflictCreate(PipelineConflictBase):
    meeting_id: int


class PipelineConflictResponse(PipelineConflictBase):
    id: int
    meeting_id: int

    class Config:
        from_attributes = True


class RelocationPlanBase(BaseModel):
    conflict_id: Optional[int] = None
    plan_content: Optional[str] = None
    responsible_organization: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    priority: Optional[str] = None
    status: Optional[str] = "pending"
    dependencies: Optional[List[Dict[str, Any]]] = None


class RelocationPlanCreate(RelocationPlanBase):
    meeting_id: int


class RelocationPlanResponse(RelocationPlanBase):
    id: int
    meeting_id: int

    class Config:
        from_attributes = True


class MeetingMinutesBase(BaseModel):
    summary: Optional[str] = None
    consensus: Optional[str] = None
    action_items: Optional[List[Dict[str, Any]]] = None
    responsibility_matrix: Optional[Dict[str, Any]] = None
    timeline: Optional[List[Dict[str, Any]]] = None


class MeetingMinutesCreate(MeetingMinutesBase):
    meeting_id: int


class MeetingMinutesResponse(MeetingMinutesBase):
    id: int
    meeting_id: int
    generated_at: datetime
    emailed: bool
    emailed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PipelineDataBase(BaseModel):
    pipeline_type: str
    name: Optional[str] = None
    coordinates: List[Dict[str, float]]
    burial_depth: Optional[float] = None
    diameter: Optional[float] = None
    material: Optional[str] = None
    stake_number: Optional[str] = None
    ownership: Optional[str] = None


class PipelineDataCreate(PipelineDataBase):
    pass


class PipelineDataResponse(PipelineDataBase):
    id: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class GeologicalLayerBase(BaseModel):
    layer_name: Optional[str] = None
    layer_type: Optional[str] = None
    depth_from: Optional[float] = None
    depth_to: Optional[float] = None
    coordinates: Optional[List[Dict[str, float]]] = None
    properties: Optional[Dict[str, Any]] = None
    color: Optional[str] = None


class GeologicalLayerCreate(GeologicalLayerBase):
    pass


class GeologicalLayerResponse(GeologicalLayerBase):
    id: int

    class Config:
        from_attributes = True


class ProcessingStatusResponse(BaseModel):
    status: str
    progress: int
    message: Optional[str] = None
    step: Optional[str] = None


class MeetingFullResponse(MeetingResponse):
    participants: List[ParticipantResponse] = []
    audio_records: List[AudioRecordResponse] = []
    transcripts: List[TranscriptResponse] = []
    pipeline_conflicts: List[PipelineConflictResponse] = []
    relocation_plans: List[RelocationPlanResponse] = []
    meeting_minutes: Optional[MeetingMinutesResponse] = None


class EmailRequest(BaseModel):
    meeting_id: int
    recipient_emails: List[str]
    subject: Optional[str] = None
    body: Optional[str] = None
    cc_emails: Optional[List[str]] = None
