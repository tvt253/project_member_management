from odoo import models, fields, api


class Project(models.Model):
    _inherit = 'project.project'

    department_id = fields.Many2one('hr.department', string='Phòng ban')
    project_member_ids = fields.Many2many('res.users', string='Thành viên')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['privacy_visibility'] = 'followers'
            vals['alias_name'] = False
        projects = super().create(vals_list)
        for project in projects:
            if project.project_member_ids:
                # Thêm nhân viên vào follower khi tạo mới
                project._update_project_followers(project.project_member_ids.partner_id.ids)
        return projects


    def write(self, vals):
        # Lưu lại thông tin cũ để so sánh cho việc Unsubscribe
        old_manager_partner = self.user_id.partner_id if self.user_id else False
        old_member_partners = {p.id for p in self.project_member_ids.mapped('partner_id')}

        # Nếu thay đổi Trưởng dự án (user_id)
        if 'user_id' in vals:
            new_manager_id = vals.get('user_id')
            for project in self:
                # Tự động thêm Manager mới vào danh sách thành viên nếu chưa có
                if new_manager_id:
                    # Lệnh (4, ID) thêm bản ghi vào Many2many nếu chưa tồn tại
                    project.write({'project_member_ids': [(4, new_manager_id)]})

        res = super(Project, self).write(vals)

        # Đồng bộ Follower khi danh sách thành viên thay đổi
        if 'project_member_ids' in vals or 'user_id' in vals:
            for project in self:
                new_member_partners = set(project.project_member_ids.mapped('partner_id').ids)

                # Thêm người mới vào Follower
                to_subscribe = list(new_member_partners - old_member_partners)
                if to_subscribe:
                    project.message_subscribe(partner_ids=to_subscribe)

                # Hủy theo dõi người bị xóa
                to_unsubscribe = list(old_member_partners - new_member_partners)
                if to_unsubscribe:
                    project.message_unsubscribe(partner_ids=to_unsubscribe)

        return res

    def _update_project_followers(self, partner_ids):
        self.ensure_one()
        current_followers = self.message_follower_ids.mapped('partner_id').ids
        new_partners = [p for p in partner_ids if p not in current_followers]
        if new_partners:
            self.message_subscribe(partner_ids=new_partners)