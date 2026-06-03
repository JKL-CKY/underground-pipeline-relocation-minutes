import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from typing import List, Dict, Any, Optional
from datetime import datetime
import os

from config import settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self):
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD
        self.from_email = settings.SMTP_FROM_EMAIL
        self.municipal_email = settings.MUNICIPAL_EMAIL

    def _create_connection(self):
        try:
            server = smtplib.SMTP(self.smtp_host, self.smtp_port)
            server.starttls()
            if self.smtp_user and self.smtp_password:
                server.login(self.smtp_user, self.smtp_password)
            return server
        except Exception as e:
            logger.error(f"Failed to create SMTP connection: {e}")
            raise

    def send_email(
        self,
        to_emails: List[str],
        subject: str,
        body: str,
        cc_emails: Optional[List[str]] = None,
        bcc_emails: Optional[List[str]] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
        is_html: bool = False
    ) -> bool:
        try:
            msg = MIMEMultipart()
            msg['From'] = self.from_email
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = subject

            if cc_emails:
                msg['Cc'] = ', '.join(cc_emails)

            if is_html:
                msg.attach(MIMEText(body, 'html'))
            else:
                msg.attach(MIMEText(body, 'plain'))

            if attachments:
                for att in attachments:
                    file_path = att.get('path')
                    file_name = att.get('name', os.path.basename(file_path))

                    if os.path.exists(file_path):
                        with open(file_path, 'rb') as f:
                            part = MIMEBase('application', 'octet-stream')
                            part.set_payload(f.read())
                        encoders.encode_base64(part)
                        part.add_header(
                            'Content-Disposition',
                            f'attachment; filename= {file_name}'
                        )
                        msg.attach(part)

            recipients = to_emails
            if cc_emails:
                recipients.extend(cc_emails)
            if bcc_emails:
                recipients.extend(bcc_emails)

            server = self._create_connection()
            text = msg.as_string()
            server.sendmail(self.from_email, recipients, text)
            server.quit()

            logger.info(f"Email sent successfully to {', '.join(recipients)}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    def generate_meeting_minutes_email(
        self,
        meeting_info: Dict[str, Any],
        minutes_data: Dict[str, Any],
        conflicts: List[Dict[str, Any]],
        relocation_plans: List[Dict[str, Any]]
    ) -> tuple[str, str]:
        subject = f"【会议纪要】{meeting_info.get('title', '地下管线迁改协调会议')}"

        html_body = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; line-height: 1.6; color: #333; }}
                .header {{ background: #1e3a5f; color: white; padding: 20px; border-radius: 5px; }}
                .section {{ margin: 20px 0; padding: 15px; background: #f8f9fa; border-radius: 5px; }}
                .section h3 {{ color: #1e3a5f; border-bottom: 2px solid #1e3a5f; padding-bottom: 10px; }}
                .conflict-item {{ border-left: 4px solid #ff6b6b; padding-left: 15px; margin: 10px 0; }}
                .plan-item {{ border-left: 4px solid #4ecdc4; padding-left: 15px; margin: 10px 0; }}
                .responsibility-table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
                .responsibility-table th, .responsibility-table td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
                .responsibility-table th {{ background: #1e3a5f; color: white; }}
                .timeline-item {{ display: flex; margin: 10px 0; }}
                .timeline-date {{ flex: 0 0 120px; font-weight: bold; color: #1e3a5f; }}
                .timeline-content {{ flex: 1; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>{meeting_info.get('title', '地下管线迁改协调会议')}</h2>
                <p>会议时间: {meeting_info.get('meeting_date', '未指定')}</p>
                <p>会议地点: {meeting_info.get('location', '未指定')}</p>
                <p>项目名称: {meeting_info.get('project_name', '未指定')}</p>
            </div>

            <div class="section">
                <h3>一、会议摘要</h3>
                <p>{minutes_data.get('summary', '无')}</p>
            </div>

            <div class="section">
                <h3>二、共识要点</h3>
                <p>{minutes_data.get('consensus', '无')}</p>
            </div>

            <div class="section">
                <h3>三、管位冲突识别</h3>
                {''.join([f'''
                <div class="conflict-item">
                    <strong>冲突点 {i+1}:</strong>
                    <p>{conflict.get('description', '无描述')}</p>
                    <p>位置: {conflict.get('location', '未指定')} | 桩号: {', '.join(conflict.get('stake_numbers', ['未指定']))}</p>
                </div>
                ''' for i, conflict in enumerate(conflicts)]) if conflicts else '<p>未识别到明确的管位冲突</p>'}
            </div>

            <div class="section">
                <h3>四、迁改方案</h3>
                {''.join([f'''
                <div class="plan-item">
                    <strong>方案 {i+1}:</strong>
                    <p>{plan.get('plan_content', '无内容')}</p>
                    <p>责任单位: {plan.get('responsible_organization', '未指定')} | 优先级: {plan.get('priority', '未指定')}</p>
                </div>
                ''' for i, plan in enumerate(relocation_plans)]) if relocation_plans else '<p>暂无迁改方案</p>'}
            </div>

            <div class="section">
                <h3>五、责任矩阵</h3>
                <table class="responsibility-table">
                    <tr><th>责任单位</th><th>职责</th></tr>
                    {''.join([f'<tr><td>{org}</td><td>{resp}</td></tr>' for org, resp in minutes_data.get('responsibility_matrix', {}).items()])}
                </table>
            </div>

            <div class="section">
                <h3>六、时间安排</h3>
                {''.join([f'''
                <div class="timeline-item">
                    <div class="timeline-date">{item.get('date', '未指定')}</div>
                    <div class="timeline-content">{item.get('milestone', '无')}</div>
                </div>
                ''' for item in minutes_data.get('timeline', [])])}
            </div>

            <div class="section">
                <h3>七、行动事项</h3>
                <table class="responsibility-table">
                    <tr><th>任务</th><th>责任单位</th><th>截止日期</th><th>优先级</th></tr>
                    {''.join([f'''
                    <tr>
                        <td>{item.get('task', '无')}</td>
                        <td>{item.get('organization', '未指定')}</td>
                        <td>{item.get('deadline', '未指定')}</td>
                        <td>{item.get('priority', '未指定')}</td>
                    </tr>
                    ''' for item in minutes_data.get('action_items', [])])}
                </table>
            </div>

            <div class="footer">
                <p>此邮件由地下管线迁改协调系统自动生成，请各单位按照会议纪要要求落实相关工作。</p>
                <p>抄送: 市政工程处 {self.municipal_email}</p>
                <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
        </body>
        </html>
        """

        plain_body = f"""
        {meeting_info.get('title', '地下管线迁改协调会议')}

        会议时间: {meeting_info.get('meeting_date', '未指定')}
        会议地点: {meeting_info.get('location', '未指定')}
        项目名称: {meeting_info.get('project_name', '未指定')}

        【会议摘要】
        {minutes_data.get('summary', '无')}

        【共识要点】
        {minutes_data.get('consensus', '无')}

        【管位冲突识别】
        {''.join([f'{i+1}. {conflict.get("description", "无描述")}' for i, conflict in enumerate(conflicts)]) if conflicts else '未识别到明确的管位冲突'}

        【迁改方案】
        {''.join([f'{i+1}. {plan.get("plan_content", "无内容")}' for i, plan in enumerate(relocation_plans)]) if relocation_plans else '暂无迁改方案'}

        【责任矩阵】
        {''.join([f'{org}: {resp}' for org, resp in minutes_data.get('responsibility_matrix', {}).items()])}

        【时间安排】
        {''.join([f'{item.get("date", "未指定")}: {item.get("milestone", "无")}' for item in minutes_data.get('timeline', [])])}

        【行动事项】
        {''.join([f'- {item.get("task", "无")} ({item.get("organization", "未指定")}, {item.get("deadline", "未指定")})' for item in minutes_data.get('action_items', [])])}

        ---
        此邮件由地下管线迁改协调系统自动生成。
        抄送: 市政工程处 {self.municipal_email}
        生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """

        return subject, html_body

    def send_meeting_minutes(
        self,
        meeting_info: Dict[str, Any],
        minutes_data: Dict[str, Any],
        conflicts: List[Dict[str, Any]],
        relocation_plans: List[Dict[str, Any]],
        participant_emails: List[str],
        additional_cc: Optional[List[str]] = None
    ) -> bool:
        subject, html_body = self.generate_meeting_minutes_email(
            meeting_info,
            minutes_data,
            conflicts,
            relocation_plans
        )

        cc_emails = [self.municipal_email]
        if additional_cc:
            cc_emails.extend(additional_cc)

        return self.send_email(
            to_emails=participant_emails,
            subject=subject,
            body=html_body,
            cc_emails=cc_emails,
            is_html=True
        )


email_service = EmailService()
