import io
import base64
import pandas as pd
from datetime import datetime
from odoo import models, _
from odoo.exceptions import UserError


class ProjectTaskKPIReportBase(models.AbstractModel):
    _name = 'project.task.kpi.report.base'
    _description = 'KPI Report Logic with Pandas & Openpyxl'

    def generate_excel(self, lines, type_name, is_department=False):
        # 1. Thu thập dữ liệu
        data = []
        for l in lines:
            data.append({
                'Phòng ban': l.member_id.department_id.name or 'N/A',
                'Nhân viên': l.member_id.name,
                'Nhiệm vụ': f"{l.task_id.name} ({l.task_id.create_uid.name})",
                'Trạng thái': 'Hoàn thành' if l.task_id.task_state_kpi == 'done' else 'Quá hạn',
                'Điểm Giao': l.planned_score or 0.0,
                'Điểm Chấm': l.actual_score if l.task_id.task_state_kpi == 'done' else 0.0,
            })

        if not data:
            raise UserError(_("Không có dữ liệu trong khoảng thời gian và bộ lọc đã chọn!"))

        df = pd.DataFrame(data)
        output = io.BytesIO()

        # 2. Xử lý xuất file
        # Sử dụng engine openpyxl
        with pd.ExcelWriter(output, engine='openpyxl') as writer:

            # --- SHEET 1: TỔNG HỢP ---
            group_cols = ['Phòng ban', 'Nhân viên'] if is_department else ['Nhân viên']
            summary_df = df.groupby(group_cols).agg({
                'Điểm Giao': 'sum',
                'Điểm Chấm': 'sum'
            }).reset_index()

            summary_df['Tỷ lệ KPI'] = summary_df['Điểm Chấm'] / summary_df['Điểm Giao']
            summary_df.rename(columns={'Điểm Chấm': 'Tổng thực tế', 'Điểm Giao': 'Tổng điểm giao'}, inplace=True)
            summary_df.to_excel(writer, sheet_name='Tổng hợp KPI', index=False)

            # --- SHEET 2: CHI TIẾT ---
            done_df = df[df['Trạng thái'] == 'Hoàn thành'].drop(columns=['Trạng thái'])
            overdue_df = df[df['Trạng thái'] == 'Quá hạn'].drop(columns=['Trạng thái', 'Điểm Chấm'])

            # Luôn tạo sheet chi tiết dù rỗng để tránh lỗi "At least one sheet must be visible"
            done_df.to_excel(writer, sheet_name='Chi tiết Hoàn thành', index=False)
            overdue_df.to_excel(writer, sheet_name='Chi tiết Quá hạn', index=False)

            # 3. Làm đẹp bằng Openpyxl
            self._apply_styles(writer)

        # 4. Trả file về Odoo
        output.seek(0)
        file_data = base64.b64encode(output.read())  # Dùng b64encode chuẩn
        attachment = self.env['ir.attachment'].create({
            'name': f'KPI_{type_name}_{datetime.now().strftime("%Y%m%d")}.xlsx',
            'type': 'binary',
            'datas': file_data,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self'
        }

    def _apply_styles(self, writer):
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        header_fill = PatternFill(start_color='1F4E78', end_color='1F4E78', fill_type='solid')
        white_font = Font(color='FFFFFF', bold=True)
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'),
                             top=Side(style='thin'), bottom=Side(style='thin'))

        for sheet_name in writer.sheets:
            ws = writer.sheets[sheet_name]
            # Format Header (Dòng 1)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = white_font
                cell.alignment = Alignment(horizontal='center', valign='center')
                cell.border = thin_border

            # Auto-size cột
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                ws.column_dimensions[column_letter].width = max_length + 5