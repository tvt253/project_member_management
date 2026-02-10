from odoo import models, fields, api, _
from datetime import timedelta


class ProjectTaskKPIIndividualReportWizard(models.TransientModel):
    _name = 'project.task.kpi.individual.report.wizard'

    start_date = fields.Date(string='Từ ngày', required=True)
    end_date = fields.Date(string='Đến ngày', required=True)
    # Bỏ required để nếu trống thì tải toàn bộ
    member_ids = fields.Many2many('hr.employee', string='Nhân viên',required=True)

    def action_export_excel(self):
        # Xử lý mốc thời gian để lấy hết dữ liệu ngày cuối cùng
        next_day = self.end_date + timedelta(days=1)

        domain = [
            ('task_id.date_deadline', '>=', self.start_date),
            ('task_id.date_deadline', '<', next_day),
            ('task_id.task_state_kpi', '=', 'done'),
        ]

        # Nếu chọn đích danh nhân viên thì lọc theo ID nhân viên
        # if self.member_ids:
        #     domain.append(('member_id', 'in', self.member_ids.ids))

        lines = self.env['project.task.kpi.line'].search(domain)


        return self.env['project.task.kpi.report.base'].generate_excel(lines, "Ca_Nhan", is_department=False)