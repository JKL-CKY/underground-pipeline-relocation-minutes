from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey, JSON, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

from config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    meeting_date = Column(DateTime, default=datetime.now)
    location = Column(String(255))
    project_name = Column(String(255))
    project_location = Column(String(255))
    status = Column(String(50), default="pending")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    participants = relationship("Participant", back_populates="meeting")
    audio_records = relationship("AudioRecord", back_populates="meeting")
    transcripts = relationship("Transcript", back_populates="meeting")
    pipeline_conflicts = relationship("PipelineConflict", back_populates="meeting")
    relocation_plans = relationship("RelocationPlan", back_populates="meeting")
    meeting_minutes = relationship("MeetingMinutes", back_populates="meeting", uselist=False)


class Participant(Base):
    __tablename__ = "participants"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    name = Column(String(100), nullable=False)
    organization = Column(String(200))
    organization_type = Column(String(100))
    role = Column(String(100))
    contact_info = Column(String(200))
    speaker_id = Column(String(50))

    meeting = relationship("Meeting", back_populates="participants")


class AudioRecord(Base):
    __tablename__ = "audio_records"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(255))
    duration = Column(Float)
    file_size = Column(Float)
    processing_status = Column(String(50), default="pending")
    created_at = Column(DateTime, default=datetime.now)

    meeting = relationship("Meeting", back_populates="audio_records")
    diarization_result = relationship("DiarizationResult", back_populates="audio_record", uselist=False)


class DiarizationResult(Base):
    __tablename__ = "diarization_results"

    id = Column(Integer, primary_key=True, index=True)
    audio_record_id = Column(Integer, ForeignKey("audio_records.id"))
    result_data = Column(JSON)
    speaker_count = Column(Integer)
    processed_at = Column(DateTime, default=datetime.now)

    audio_record = relationship("AudioRecord", back_populates="diarization_result")


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    audio_record_id = Column(Integer, ForeignKey("audio_records.id"))
    content = Column(Text, nullable=False)
    language = Column(String(50), default="zh")
    segments = Column(JSON)
    created_at = Column(DateTime, default=datetime.now)

    meeting = relationship("Meeting", back_populates="transcripts")


class PipelineConflict(Base):
    __tablename__ = "pipeline_conflicts"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    description = Column(Text)
    location = Column(String(255))
    stake_number = Column(String(100))
    burial_depth = Column(Float)
    pipeline_type_a = Column(String(100))
    pipeline_type_b = Column(String(100))
    organization_a = Column(String(200))
    organization_b = Column(String(200))
    conflict_type = Column(String(100))
    severity = Column(String(50))
    status = Column(String(50), default="identified")
    extracted_from = Column(String(255))
    confidence = Column(Float)

    meeting = relationship("Meeting", back_populates="pipeline_conflicts")


class RelocationPlan(Base):
    __tablename__ = "relocation_plans"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    conflict_id = Column(Integer, ForeignKey("pipeline_conflicts.id"))
    plan_content = Column(Text)
    responsible_organization = Column(String(200))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    priority = Column(String(50))
    status = Column(String(50), default="pending")
    dependencies = Column(JSON)

    meeting = relationship("Meeting", back_populates="relocation_plans")


class ResponsibilityMatrix(Base):
    __tablename__ = "responsibility_matrix"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    organization = Column(String(200), nullable=False)
    responsibility = Column(Text)
    tasks = Column(JSON)
    deadlines = Column(JSON)
    contact_person = Column(String(100))

    meeting_id_fk = Column(Integer, ForeignKey("meetings.id"))


class MeetingMinutes(Base):
    __tablename__ = "meeting_minutes"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id"))
    summary = Column(Text)
    consensus = Column(Text)
    action_items = Column(JSON)
    responsibility_matrix = Column(JSON)
    timeline = Column(JSON)
    generated_at = Column(DateTime, default=datetime.now)
    emailed = Column(Boolean, default=False)
    emailed_at = Column(DateTime)

    meeting = relationship("Meeting", back_populates="meeting_minutes")


class PipelineData(Base):
    __tablename__ = "pipeline_data"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_type = Column(String(100), nullable=False)
    name = Column(String(255))
    coordinates = Column(JSON)
    burial_depth = Column(Float)
    diameter = Column(Float)
    material = Column(String(100))
    stake_number = Column(String(100))
    ownership = Column(String(200))
    status = Column(String(50), default="active")
    created_at = Column(DateTime, default=datetime.now)


class GeologicalLayer(Base):
    __tablename__ = "geological_layers"

    id = Column(Integer, primary_key=True, index=True)
    layer_name = Column(String(100))
    layer_type = Column(String(100))
    depth_from = Column(Float)
    depth_to = Column(Float)
    coordinates = Column(JSON)
    properties = Column(JSON)
    color = Column(String(50))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
