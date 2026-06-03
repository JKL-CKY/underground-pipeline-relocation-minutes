from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./pipeline_coordination.db"
    OPENAI_API_KEY: str = ""
    HF_TOKEN: str = ""
    SMTP_HOST: str = "smtp.example.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "no-reply@example.com"
    MUNICIPAL_EMAIL: str = "municipal@example.com"
    UPLOAD_DIR: str = "./uploads"
    OUTPUT_DIR: str = "./outputs"
    WHISPER_MODEL: str = "base"
    SPACY_MODEL: str = "zh_core_web_sm"

    class Config:
        env_file = ".env"


settings = Settings()

PIPELINE_TYPES = {
    "gas": {"name": "燃气管道", "color": "#ff6b6b", "unit": "MPa"},
    "power": {"name": "电力管线", "color": "#ffd93d", "unit": "kV"},
    "communication": {"name": "通信管线", "color": "#6bcb77", "unit": "芯"},
    "water": {"name": "自来水管道", "color": "#4d96ff", "unit": "mm"},
    "sewage": {"name": "污水管道", "color": "#6c5ce7", "unit": "mm"},
    "heat": {"name": "热力管道", "color": "#fd9644", "unit": "℃"},
}

ORGANIZATION_TYPES = {
    "gas_company": "燃气公司",
    "power_company": "电力公司",
    "communication_company": "通信公司",
    "water_company": "自来水公司",
    "subway_company": "地铁公司",
    "municipal_department": "市政工程处",
    "construction_unit": "施工单位",
    "design_unit": "设计单位",
}
