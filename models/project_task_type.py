from odoo import models, fields, api

class ProjectTaskType(models.Model):
    _inherit = 'project.task.type'

    # Trường mapping state mặc định
    case_default = fields.Boolean(
        string="Default for New Projects",
        help="If you check this field, this stage will be proposed by default "
        "on each new project. It will not assign this stage to existing "
        "projects.",
    )

    @api.model
    def _get_selection_state(self):
        # Truy cập metadata của model project.task
        task_fields = self.env['project.task'].fields_get(['state'])
        return task_fields.get('state', {}).get('selection', [])

    default_state = fields.Selection(selection=_get_selection_state, string="State mặc định")