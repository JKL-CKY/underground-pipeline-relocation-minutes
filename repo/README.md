# 城市地下管线迁改协调会议系统

## 项目概述

这是一个全栈应用，用于城市地下管线迁改协调会议的智能化管理。系统集成了三维地质模型可视化、多产权单位协商录音处理、智能语音转写、实体提取、会议纪要自动生成等功能。

## 技术架构

### 后端技术栈
- **FastAPI**: Python Web框架，提供RESTful API
- **SQLAlchemy**: ORM数据库操作
- **SQLite**: 数据库（可替换为PostgreSQL/MySQL）
- **Whisper (OpenAI)**: 语音转写
- **pyannote.audio**: 说话人分离（区分自来水、燃气、地铁等代表）
- **spaCy**: 中文实体提取（桩号、埋深等）
- **OpenAI GPT**: 会议摘要生成、迁改方案共识、责任矩阵
- **SMTP**: 邮件通知（抄送市政工程处）

### 前端技术栈
- **Three.js**: 三维地质模型可视化
- **原生JavaScript**: 交互逻辑
- **HTML5/CSS3**: 界面设计

## 目录结构

```
auto106/
├── main.py                    # FastAPI主应用入口
├── config.py                  # 配置管理
├── database.py                # 数据库模型和连接
├── schemas.py                 # Pydantic数据模型
├── audio_processor.py         # 音频处理模块（Whisper + pyannote）
├── nlp_processor.py           # NLP处理模块（spaCy + OpenAI）
├── email_service.py           # 邮件通知服务
├── requirements.txt           # Python依赖
├── .env.example               # 环境变量示例
└── static/
    └── index.html             # 前端三维可视化页面
```

## 核心功能

### 1. 三维地质模型可视化
- 叠加展示燃气、电力、通信、自来水等管网
- 支持图层显隐控制
- 三维交互（旋转、缩放、平移）
- 管位冲突点标记

### 2. 音频处理流程
1. 上传会议录音（支持MP3、WAV、M4A格式）
2. **Whisper** 语音转写为文本
3. **pyannote** 说话人分离，区分不同单位代表
4. 合并转写文本与说话人信息

### 3. NLP智能分析
1. **spaCy** 提取实体：
   - 桩号（如 K1+050）
   - 埋深（如 1.5米）
   - 管线类型
   - 组织机构
2. **OpenAI GPT** 生成：
   - 会议摘要
   - 迁改方案共识
   - 责任矩阵
   - 时序安排

### 4. 会议纪要生成
- 自动整合所有分析结果
- 生成结构化会议纪要
- 支持邮件发送，自动抄送市政工程处

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt

# 下载spaCy中文模型
python -m spacy download zh_core_web_sm
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入以下信息：
- `OPENAI_API_KEY`: OpenAI API密钥
- `HF_TOKEN`: Hugging Face Token（用于pyannote）
- `SMTP_*`: 邮件服务器配置
- `MUNICIPAL_EMAIL`: 市政工程处邮箱

### 3. 启动服务

```bash
python main.py
```

访问 `http://localhost:8000` 查看应用。

### 4. 加载示例数据

点击页面中「📦 加载示例数据」按钮，或调用API：

```bash
curl -X POST http://localhost:8000/api/populate-sample-data
```

## API接口

### 会议管理
- `GET /api/meetings` - 获取会议列表
- `POST /api/meetings` - 创建会议
- `GET /api/meetings/{id}` - 获取会议详情
- `PUT /api/meetings/{id}` - 更新会议

### 音频处理
- `POST /api/meetings/{id}/upload-audio` - 上传录音
- `POST /api/meetings/{id}/process-audio/{audio_id}` - 处理音频
- `GET /api/meetings/{id}/processing-status` - 获取处理进度

### 会议纪要
- `GET /api/meetings/{id}/minutes` - 获取会议纪要
- `POST /api/meetings/{id}/send-email` - 发送会议纪要邮件

### 管线数据
- `GET /api/pipelines` - 获取管线数据
- `POST /api/pipelines` - 创建管线数据
- `GET /api/geological-layers` - 获取地质图层数据

## 数据模型

### 核心实体
- **Meeting**: 会议基本信息
- **Participant**: 参会人员
- **AudioRecord**: 音频记录
- **Transcript**: 转写文本
- **PipelineConflict**: 管位冲突
- **RelocationPlan**: 迁改方案
- **MeetingMinutes**: 会议纪要
- **PipelineData**: 管线数据
- **GeologicalLayer**: 地质图层

## 使用流程

1. **创建会议**: 录入会议基本信息
2. **添加参会人员**: 录入各单位代表信息
3. **上传录音**: 上传会议录音文件
4. **处理音频**: 系统自动进行转写、说话人分离、实体提取
5. **查看结果**: 查看识别的冲突点和生成的会议纪要
6. **发送邮件**: 将会议纪要发送给各参会单位，抄送市政工程处
7. **三维可视化**: 在三维模型中查看管网分布和冲突点位置

## 注意事项

1. 首次运行会自动下载AI模型，需要较长时间
2. 音频处理时间取决于录音长度，建议分段处理长录音
3. 确保有足够的磁盘空间存储上传的音频文件
4. OpenAI API使用会产生费用，请合理控制调用频率

## 扩展建议

- 接入更多管线数据格式（SHP、CAD等）
- 支持实时语音转写
- 增加冲突检测算法，自动识别管线交叉
- 集成施工进度跟踪
- 移动端适配
