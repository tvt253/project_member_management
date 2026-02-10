# models/res_users.py
from odoo import models, fields, api

class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.depends('name', 'employee_id.department_id')
    def _compute_display_name(self):
        super()._compute_display_name()
        for user in self:
            # Kiểm tra xem user có liên kết với nhân viên và phòng ban không
            job_id = user.employee_id.job_id.name
            if job_id:
                user.display_name = f"{user.name} ({job_id})"
            else:
                user.display_name = user.name