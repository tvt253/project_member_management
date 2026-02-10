from odoo import models, fields, api
import io, xlwt, base64

class ProjectTaskKPIDepartmentReportWizard(models.TransientModel):
    _name = 'project.task.kpi.department.report.wizard'
    _description = 'Báo cáo KPI Phòng ban'

    start_date = fields.Date(string='Từ ngày', required=True)
    end_date = fields.Date(string='Đến ngày', required=True)
    department_ids = fields.Many2many('hr.department', string='Phòng ban', required=True)

    def action_export_excel(self):
        employees = self.env['hr.employee'].search([('department_id', 'in', self.department_ids.ids)])
        domain = [('task_id.date_deadline', '>=', self.start_date),
                  ('task_id.date_deadline', '<=', self.end_date),
                  ('member_id', 'in', employees.ids)]

        lines = self.env['project.task.kpi.line'].search(domain)
        return self.env['project.task.kpi.report.base'].generate_excel(lines, "Phòng ban", is_department=True)