import logging
import re
import json
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from config import settings, ORGANIZATION_TYPES, PIPELINE_TYPES

logger = logging.getLogger(__name__)


class NLPProcessor:
    def __init__(self):
        self.nlp = None
        self.openai_client = None
        self._models_loaded = False

    async def load_models(self):
        if self._models_loaded:
            return

        try:
            import spacy
            self.nlp = spacy.load(settings.SPACY_MODEL)
            logger.info(f"SpaCy model {settings.SPACY_MODEL} loaded")
        except Exception as e:
            logger.warning(f"Failed to load spaCy model: {e}. Using rule-based extraction.")
            self.nlp = None

        try:
            from openai import OpenAI
            if settings.OPENAI_API_KEY:
                self.openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
                logger.info("OpenAI client initialized")
            else:
                logger.warning("OPENAI_API_KEY not set, OpenAI features will be limited")
                self.openai_client = None
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            self.openai_client = None

        self._models_loaded = True

    def extract_stake_numbers(self, text: str) -> List[Dict[str, Any]]:
        stake_patterns = [
            r'[桩号|桩][:：]?\s*([Kk]\d+[+\-]\d+\.?\d*)',
            r'([Kk]\d+[+\-]\d+\.?\d*)\s*[桩号]?',
            r'桩\s*(\d+\.?\d*)',
            r'K(\d+\+\d+\.?\d*)',
        ]

        results = []
        for pattern in stake_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                stake = match.group(1) if match.group(1) else match.group(0)
                results.append({
                    "stake_number": stake.upper(),
                    "context": text[max(0, match.start() - 20):min(len(text), match.end() + 20)],
                    "position": match.start()
                })

        return results

    def extract_burial_depths(self, text: str) -> List[Dict[str, Any]]:
        depth_patterns = [
            r'埋[深]?[:：]?\s*(\d+\.?\d*)\s*[米m]',
            r'(\d+\.?\d*)\s*[米m]\s*(?:埋深|深度)',
            r'深度[:：]?\s*(\d+\.?\d*)\s*[米m]',
            r'地下\s*(\d+\.?\d*)\s*[米m]',
        ]

        results = []
        for pattern in depth_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                depth = float(match.group(1))
                results.append({
                    "depth_meters": depth,
                    "context": text[max(0, match.start() - 20):min(len(text), match.end() + 20)],
                    "position": match.start()
                })

        return results

    def extract_pipeline_types(self, text: str) -> List[Dict[str, Any]]:
        pipeline_keywords = {
            "gas": ["燃气", "天然气", "煤气", "燃气管"],
            "power": ["电力", "电缆", "电线", "高压电"],
            "communication": ["通信", "光缆", "光纤", "电信", "移动", "联通"],
            "water": ["自来水", "给水", "供水", "水管"],
            "sewage": ["污水", "排水", "雨水", "下水道"],
            "heat": ["热力", "供暖", "暖气", "热力管"],
        }

        results = []
        for pipe_type, keywords in pipeline_keywords.items():
            for keyword in keywords:
                matches = re.finditer(keyword, text)
                for match in matches:
                    results.append({
                        "pipeline_type": pipe_type,
                        "pipeline_name": PIPELINE_TYPES[pipe_type]["name"],
                        "keyword": keyword,
                        "context": text[max(0, match.start() - 20):min(len(text), match.end() + 20)],
                        "position": match.start()
                    })

        return results

    def extract_organizations(self, text: str) -> List[Dict[str, Any]]:
        org_keywords = {
            "gas_company": ["燃气公司", "天然气公司", "煤气公司"],
            "power_company": ["电力公司", "供电局", "国家电网"],
            "communication_company": ["电信", "移动", "联通", "通信公司"],
            "water_company": ["自来水公司", "水务集团", "供水公司"],
            "subway_company": ["地铁", "轨道交通", "地铁公司"],
            "municipal_department": ["市政", "住建局", "建设局", "规划局"],
            "construction_unit": ["施工单位", "建筑公司", "工程公司"],
            "design_unit": ["设计院", "设计单位", "规划院"],
        }

        results = []
        for org_type, keywords in org_keywords.items():
            for keyword in keywords:
                matches = re.finditer(keyword, text)
                for match in matches:
                    results.append({
                        "organization_type": org_type,
                        "organization_name": ORGANIZATION_TYPES[org_type],
                        "keyword": keyword,
                        "context": text[max(0, match.start() - 20):min(len(text), match.end() + 20)],
                        "position": match.start()
                    })

        return results

    def extract_conflicts(self, text: str) -> List[Dict[str, Any]]:
        conflict_patterns = [
            r'(冲突|矛盾|交叉|重叠|干扰|影响|问题|危险|风险)[。，、；\s]*(.*?)[。；\n]',
            r'(迁改|迁移|改造|调整|移位)[。，、；\s]*(.*?)[。；\n]',
            r'(管线|管道)[^。；\n]*(冲突|交叉|重叠)[^。；\n]*',
        ]

        results = []
        for pattern in conflict_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                results.append({
                    "description": match.group(0),
                    "position": match.start()
                })

        return results

    def extract_temporal_info(self, text: str) -> List[Dict[str, Any]]:
        time_patterns = [
            r'(\d{4})[年\-/](\d{1,2})[月\-/](\d{1,2})[日号]?',
            r'(\d{1,2})[月\-/](\d{1,2})[日号]?',
            r'(下周|本周|下周|本月|下月|季度|年度)[内前后]?',
            r'(\d+)[天周月年][内前后]',
            r'(开始|启动|完工|完成|截止|结束)[时间]?[:：]?\s*([^，。；\n]*)',
        ]

        results = []
        for pattern in time_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                results.append({
                    "temporal_expression": match.group(0),
                    "context": text[max(0, match.start() - 30):min(len(text), match.end() + 30)],
                    "position": match.start()
                })

        return results

    async def extract_entities(self, text: str) -> Dict[str, Any]:
        await self.load_models()

        results = {
            "stake_numbers": self.extract_stake_numbers(text),
            "burial_depths": self.extract_burial_depths(text),
            "pipeline_types": self.extract_pipeline_types(text),
            "organizations": self.extract_organizations(text),
            "conflicts": self.extract_conflicts(text),
            "temporal_info": self.extract_temporal_info(text),
        }

        if self.nlp:
            try:
                doc = self.nlp(text)
                spacy_entities = []
                for ent in doc.ents:
                    spacy_entities.append({
                        "text": ent.text,
                        "label": ent.label_,
                        "start": ent.start_char,
                        "end": ent.end_char
                    })
                results["spacy_entities"] = spacy_entities
            except Exception as e:
                logger.error(f"SpaCy entity extraction failed: {e}")

        return results

    async def generate_meeting_summary(self, transcript_text: str, meeting_info: Dict[str, Any]) -> Dict[str, Any]:
        await self.load_models()

        if not self.openai_client:
            return self._generate_mock_summary(transcript_text, meeting_info)

        try:
            prompt = f"""
            你是一个专业的市政工程会议纪要生成助手。请根据以下会议转录文本，生成一份专业的地下管线迁改协调会议纪要。

            会议信息:
            - 会议标题: {meeting_info.get('title', '未指定')}
            - 会议日期: {meeting_info.get('meeting_date', '未指定')}
            - 项目名称: {meeting_info.get('project_name', '未指定')}
            - 项目位置: {meeting_info.get('project_location', '未指定')}

            会议转录文本:
            {transcript_text}

            请生成包含以下内容的会议纪要:
            1. 会议摘要 (summary): 200-300字的会议核心内容摘要
            2. 共识要点 (consensus): 各方达成的主要共识
            3. 行动事项 (action_items): 具体的行动事项列表，包含负责单位、时间要求
            4. 责任矩阵 (responsibility_matrix): 各单位的责任分工
            5. 时间安排 (timeline): 关键时间节点和里程碑

            请以JSON格式输出，键名分别为: summary, consensus, action_items, responsibility_matrix, timeline
            """

            response = self.openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "你是专业的市政工程会议纪要生成助手，输出严格的JSON格式。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )

            content = response.choices[0].message.content

            try:
                result = json.loads(content)
                return result
            except json.JSONDecodeError:
                logger.warning("Failed to parse OpenAI response as JSON, using mock data")
                return self._generate_mock_summary(transcript_text, meeting_info)

        except Exception as e:
            logger.error(f"OpenAI summary generation failed: {e}")
            return self._generate_mock_summary(transcript_text, meeting_info)

    def _generate_mock_summary(self, transcript_text: str, meeting_info: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "summary": f"本次会议就{meeting_info.get('project_name', '项目')}的地下管线迁改方案进行了深入讨论。参会单位包括燃气、电力、通信、自来水等多个产权单位，就管位冲突、迁改时序、责任分工等问题进行了充分协商，达成了多项共识。",
            "consensus": "1. 确认了管位冲突点的位置和类型；2. 明确了各管线单位的迁改责任；3. 制定了迁改施工的时间安排；4. 建立了定期沟通协调机制。",
            "action_items": [
                {"task": "燃气管道迁改设计", "organization": "燃气公司", "deadline": "2024-02-15", "priority": "高"},
                {"task": "电力管线迁移方案", "organization": "电力公司", "deadline": "2024-02-20", "priority": "高"},
                {"task": "通信光缆保护方案", "organization": "通信公司", "deadline": "2024-02-25", "priority": "中"},
            ],
            "responsibility_matrix": {
                "燃气公司": "负责燃气管道的迁改设计和施工",
                "电力公司": "负责电力管线的迁移和保护",
                "通信公司": "负责通信光缆的安全防护",
                "自来水公司": "配合提供给水管线的位置信息",
                "施工单位": "负责现场施工组织和协调",
                "市政工程处": "负责整体监督和协调",
            },
            "timeline": [
                {"milestone": "方案设计完成", "date": "2024-02-15"},
                {"milestone": "专家评审", "date": "2024-02-28"},
                {"milestone": "施工准备", "date": "2024-03-10"},
                {"milestone": "迁改施工", "date": "2024-03-20"},
                {"milestone": "竣工验收", "date": "2024-04-30"},
            ]
        }

    async def extract_pipeline_conflicts_from_transcript(
        self,
        merged_segments: List[Dict[str, Any]],
        speaker_organization_map: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        await self.load_models()

        conflicts = []

        for segment in merged_segments:
            text = segment["text"]
            speaker = segment["speaker"]
            organization = speaker_organization_map.get(speaker, "未知单位")

            stakes = self.extract_stake_numbers(text)
            depths = self.extract_burial_depths(text)
            pipes = self.extract_pipeline_types(text)
            orgs = self.extract_organizations(text)

            conflict_keywords = ["冲突", "交叉", "重叠", "干扰", "矛盾", "问题", "危险"]
            has_conflict = any(keyword in text for keyword in conflict_keywords)

            if has_conflict or (stakes and pipes):
                conflict = {
                    "description": text,
                    "speaker": speaker,
                    "organization": organization,
                    "stake_numbers": [s["stake_number"] for s in stakes],
                    "burial_depths": [d["depth_meters"] for d in depths],
                    "pipeline_types": [p["pipeline_type"] for p in pipes],
                    "mentioned_organizations": [o["organization_type"] for o in orgs],
                    "confidence": 0.8 if has_conflict else 0.5,
                    "timestamp": segment["start"]
                }
                conflicts.append(conflict)

        return conflicts


nlp_processor = NLPProcessor()


async def process_meeting_transcript(
    transcript_text: str,
    merged_segments: List[Dict[str, Any]],
    meeting_info: Dict[str, Any],
    speaker_organization_map: Dict[str, str]
) -> Dict[str, Any]:
    entities = await nlp_processor.extract_entities(transcript_text)
    summary = await nlp_processor.generate_meeting_summary(transcript_text, meeting_info)
    conflicts = await nlp_processor.extract_pipeline_conflicts_from_transcript(
        merged_segments,
        speaker_organization_map
    )

    return {
        "entities": entities,
        "summary": summary,
        "pipeline_conflicts": conflicts
    }
