from odoo import models, fields, api


class ProjectTaskKPILine(models.Model):
    _name = 'project.task.kpi.line'
    _description = 'Chi tiết chấm điểm KPI'

    task_id = fields.Many2one('project.task', string='Công việc', ondelete='cascade')
    member_id = fields.Many2one('res.users', string='Thành viên', required=True)
    role = fields.Selection([
        ('main', 'Xử lý chính'),
        ('collab', 'Phối hợp')
    ], string='Vai trò', readonly=True)

    # Điểm gán ban đầu khi giao việc
    planned_score = fields.Integer(string='Điểm KPI giao', required=True, default=False)

    # Điểm lãnh đạo thực tế chấm
    actual_score = fields.Integer(string='Điểm KPI chấm', default=False)

    # Trạng thái chấm điểm để biết dòng này đã chốt hay chưa
    is_finalized = fields.Boolean(string='Đã chấm KPI', default=False)

    note = fields.Text(string='Ghi chú/Đánh giá')

    # Ràng buộc: Một người chỉ có 1 dòng KPI trong 1 task
    _sql_constraints = [
        ('unique_member_task', 'unique(task_id, member_id)', 'Mỗi thành viên chỉ có một dòng KPI trên một Công việc!')
    ]