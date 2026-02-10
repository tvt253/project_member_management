from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError

class ProjectTask(models.Model):
    _inherit = 'project.task'

    is_locked = fields.Boolean(string='Is Lock')
    task_code = fields.Char(string='Mã công việc', readonly=True, copy=False)
    # Trường liên kết để lọc danh sách người được gán (đã có từ trước)
    project_member_id_users = fields.Many2many(
        'res.users',
        related='project_id.project_member_ids',
        string='Thành viên nhóm',
        readonly=True
    )

    # Trường hiển thị danh sách thành viên thực tế của Task (tương tự Project)
    task_member_ids = fields.Many2many(
        'res.users',
        compute='_compute_task_member_ids',
        string='KPI nhân viên',
        help="Danh sách người dùng đang theo dõi nhiệm vụ này."
    )
    user_ids = fields.Many2many(
        domain="[('id', 'in', project_member_id_users)]"
    )
    # 1. Người giao việc: mặc định là người tạo, có thể thay đổi
    assigner_id = fields.Many2one(
        'res.users',
        string='Lãnh đạo giao việc',
        default=lambda self: self.env.user,
        domain="[('id', 'in', project_member_id_users)]",
        tracking=True,
    )

    # 2. Người phối hợp: Many2many
    collaborator_ids = fields.Many2many(
        'res.users',
        'project_task_user_collaborator_rel',
        'task_id',
        'user_id',
        string='Người phối hợp',
        domain="[('id', 'in', project_member_id_users)]",
        tracking=True
    )

    # 3. Thông tin giao việc (Text)
    assignment_detail = fields.Text(string='Nội dung giao việc', tracking=True)

    result_detail = fields.Text(string='Kết quả công việc', tracking=True)


    kpi_line_ids = fields.One2many('project.task.kpi.line', 'task_id', string='Bảng điểm KPI')

    # --- Logic tạo dòng KPI dùng chung ---
    def _update_kpi_lines_manually(self):
        """Hàm ép buộc đồng bộ khi nhấn Save"""
        for task in self:
            main_ids = task.user_ids.ids
            collab_ids = task.collaborator_ids.ids
            target_member_ids = list(set(main_ids + collab_ids))

            # Xóa dòng thừa/trống
            lines_to_unlink = task.kpi_line_ids.filtered(
                lambda l: not l.member_id or l.member_id.id not in target_member_ids)
            if lines_to_unlink:
                lines_to_unlink.unlink()

            # Thêm dòng thiếu
            existing_member_ids = task.kpi_line_ids.mapped('member_id.id')
            new_lines = []

            # Kiểm tra Xử lý chính
            for m_id in main_ids:
                if m_id not in existing_member_ids:
                    new_lines.append((0, 0, {'member_id': m_id, 'role': 'main',}))
                    existing_member_ids.append(m_id)

            # Kiểm tra Phối hợp
            for c_id in collab_ids:
                if c_id not in existing_member_ids:
                    new_lines.append((0, 0, {'member_id': c_id, 'role': 'collab',}))
                    existing_member_ids.append(c_id)

            if new_lines:
                task.write({'kpi_line_ids': new_lines})

    # 2. Hàm dùng chung để đồng bộ Follower
    def _sync_task_followers(self):
        for task in self:
            if not task.id:  # Bỏ qua nếu task chưa được tạo (bản nháp onchange)
                continue
            # 1. Lấy tất cả partner cần phải follow
            # Kết hợp: Xử lý chính + Phối hợp + Lãnh đạo
            target_partners = (task.user_ids.partner_id |
                               task.collaborator_ids.partner_id |
                               task.assigner_id.partner_id)
            # 2. Lấy danh sách partner hiện đang follow task này
            current_followers = task.message_follower_ids.mapped('partner_id')

            # 3. Lọc ra những người THỰC SỰ MỚI (để tránh lỗi "cannot follow twice")
            to_subscribe = target_partners - current_followers

            if to_subscribe:
                # Chỉ subscribe những người chưa có trong danh sách
                task.message_subscribe(partner_ids=to_subscribe.ids)

            # 4. (Tùy chọn) Hủy đăng ký những người không còn liên quan
            # Loại trừ Assigner để Lãnh đạo luôn luôn được follow
            to_unsubscribe = current_followers - target_partners
            if to_unsubscribe:
                task.message_unsubscribe(partner_ids=to_unsubscribe.ids)

    # 3. Kích hoạt khi thay đổi Project hoặc Thành viên trên Form
    @api.onchange('project_id', 'user_ids', 'collaborator_ids')
    def _onchange_member_sync(self):
        self._sync_task_followers()

    # --- 1. Giữ Onchange để hiển thị tức thời trên UI ---
    @api.onchange('user_ids', 'collaborator_ids')
    def _onchange_users_update_kpi(self):
        # 1. Xác định danh sách ID thực tế cần phải có trong KPI
        # Dùng _origin để đảm bảo lấy đúng ID từ database
        main_ids = self.user_ids._origin.ids or self.user_ids.ids
        collab_ids = self.collaborator_ids._origin.ids or self.collaborator_ids.ids
        target_member_ids = list(set(main_ids + collab_ids))

        new_commands = []

        # 2. XOÁ: Tìm những dòng KPI hiện có mà member_id không còn nằm trong target_member_ids
        for line in self.kpi_line_ids:
            # Nếu dòng không có member_id (dòng trống) hoặc member_id không còn trong danh sách chọn
            if not line.member_id or (line.member_id._origin.id or line.member_id.id) not in target_member_ids:
                new_commands.append((2, line.id))  # Lệnh xóa dòng

        # 3. THÊM: Tìm những người mới được chọn mà chưa có trong kpi_line_ids
        existing_member_ids = self.kpi_line_ids.filtered(lambda l: l.member_id).mapped(
            lambda l: l.member_id._origin.id or l.member_id.id)

        # Duyệt người xử lý chính
        for user in self.user_ids:
            u_id = user._origin.id or user.id
            if u_id and u_id not in existing_member_ids:
                new_commands.append((0, 0, {
                    'member_id': u_id,
                    'role': 'main',
                }))
                existing_member_ids.append(u_id)

        # Duyệt người phối hợp
        for collab in self.collaborator_ids:
            c_id = collab._origin.id or collab.id
            if c_id and c_id not in existing_member_ids:
                new_commands.append((0, 0, {
                    'member_id': c_id,
                    'role': 'collab',
                }))
                existing_member_ids.append(c_id)

        if new_commands:
            self.kpi_line_ids = new_commands

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # 1. Tạo mã công việc tự động từ Sequence
            if not vals.get('task_code'):
                # next_by_code sẽ tự xử lý %(day)s%(month)s%(year)s nếu đã cấu hình trong XML
                vals['task_code'] = self.env['ir.sequence'].next_by_code('project.task.code') or '/'
                vals['name'] =  vals['task_code']

        # 2. Gọi hàm create của Odoo để lưu vào Database
        tasks = super(ProjectTask, self).create(vals_list)

        # 3. Ép tạo KPI lines sau khi đã có bản ghi
        for task in tasks:
            task._update_kpi_lines_manually()

        return tasks

    # --- 3. Ghi đè Write: Cập nhật KPI khi thay đổi nhân sự và nhấn Lưu ---
    def write(self, vals):
        # 1. KIỂM TRA TRƯỚC KHI LƯU: Nếu chuyển sang trạng thái 'done'
        if vals.get('task_state_kpi') == 'done':
            for task in self:
                if not task.kpi_line_ids:
                    # Nếu quy trình bắt buộc có KPI mới được đóng task thì dùng raise ở đây
                    continue

                for line in task.kpi_line_ids:
                    # Kiểm tra xem đã nhập điểm thực tế chưa (không được để trống hoặc bằng 0)
                    if not line.actual_score:
                        raise ValidationError(
                            "Không thể hoàn thành! Nhân viên '%s' chưa được chấm điểm KPI thực tế."
                            % line.member_id.name
                        )

                # Nếu mọi dòng đã có điểm, tự động đánh dấu Chốt (is_finalized)
                task.kpi_line_ids.write({'is_finalized': True})

        # 2. GỌI HÀM WRITE GỐC
        res = super(ProjectTask, self).write(vals)

        # 3. CẬP NHẬT NHÂN SỰ: Sau khi lưu xong, nếu có đổi người thì cập nhật bảng KPI
        if 'user_ids' in vals or 'collaborator_ids' in vals:
            self._update_kpi_lines_manually()

        return res

    def unlink(self):
        for task in self:
            # Nếu người dùng không phải Admin và không phải Người giao/Người tạo
            if not self.env.is_admin() and \
               self.env.user != task.assigner_id and \
               self.env.user != task.create_uid:
                raise UserError(_("Bạn không có quyền xóa nhiệm vụ này. Chỉ Người giao việc hoặc Người tạo nhiệm vụ mới có quyền xóa."))
        return super(ProjectTask, self).unlink()


    @api.onchange('user_ids', 'collaborator_ids')
    def _compute_task_member_ids(self):
        for task in self:
            # Lấy tất cả User ID từ Xử lý chính và Phối hợp
            # Dùng toán tử | (union) để loại bỏ trùng lặp
            member_ids = (task.user_ids | task.collaborator_ids).ids
            task.task_member_ids = [(6, 0, member_ids)]

    # Cập nhật thêm một computed field để kiểm tra quyền edit kết quả trên giao diện
    is_editable_result = fields.Boolean(compute='_compute_is_editable_result')

    @api.depends('user_ids', 'collaborator_ids', 'is_locked')
    def _compute_is_editable_result(self):
        current_user = self.env.user
        for task in self:
            # Cho phép sửa nếu:
            # 1. Chưa bị khóa (is_locked = False)
            # 2. User hiện tại là người xử lý chính HOẶC người phối hợp
            is_member = current_user in (task.user_ids | task.collaborator_ids)
            task.is_editable_result = is_member and not task.is_locked



    submit_date = fields.Datetime(
        string='Thời gian gửi duyệt',
        readonly=True,
        copy=False
    )

    # Logic tự động ghi nhận khi chuyển sang "Chờ duyệt" (04_waiting_normal)
    @api.onchange('task_state_kpi')
    def _onchange_state_submit_date(self):
        for task in self:
            if task.task_state_kpi == 'waiting' and not task.submit_date:
                task.submit_date = fields.Datetime.now()
            elif task.task_state_kpi not in ['waiting', 'done']:
                # Nếu kéo ngược lại trạng thái trước đó, xóa ngày gửi
                task.submit_date = False

    # Giữ nguyên logic attachment_ids như đã xây dựng ở bước trước
    attachment_ids = fields.Many2many(
        'ir.attachment',
        compute='_compute_attachment_ids',
        string="File đính kèm"
    )

    # def _compute_attachment_ids(self):
    #     for task in self:
    #         task.attachment_ids = self.env['ir.attachment'].search([
    #             ('res_model', '=', 'project.task'),
    #             ('res_id', '=', task.id)
    #         ])
    #
    # def _inverse_attachment_ids(self):
    #     # Logic này giúp đồng bộ khi người dùng upload file ngay trên Many2many
    #     for task in self:
    #         for attachment in task.attachment_ids:
    #             if not attachment.res_id:
    #                 attachment.write({'res_model': 'project.task', 'res_id': task.id})

### các nút chuyển trạng thái
    # 1. Định nghĩa lại các trạng thái phù hợp
    # Định nghĩa trường trạng thái riêng biệt để không xung đột với Odoo
    task_state_kpi = fields.Selection([
        ('new', 'Mới'),
        ('in_progress', 'Đang xử lý'),
        ('waiting', 'Chờ duyệt'),
        ('done', 'Hoàn thành'),
        ('canceled', 'Hủy'),
    ], string='Trạng thái CV', default='new', tracking=True, copy=False)

    # 2. Các hàm xử lý nút bấm
    def action_start_working(self):
        """Mới -> Đang xử lý"""
        for record in self:
            record.state = '01_in_progress'
            record.task_state_kpi = 'in_progress'

    def action_submit_for_approval(self):
        """Đang xử lý -> Chờ duyệt"""
        for record in self:
            # Kiểm tra bắt buộc nhập kết quả
            if not record.result_detail or record.result_detail.strip() == "":
                raise ValidationError("Bạn phải nhập 'Kết quả công việc' trước khi gửi duyệt!")

            # Cập nhật thời gian gửi duyệt tự động
            record.submit_date = fields.Datetime.now()
            record.state = '04_waiting_normal'
            record.task_state_kpi = 'waiting'

    def action_approve(self):
        """Chờ duyệt -> Hoàn thành"""
        for record in self:
            # Kiểm tra bắt buộc chấm điểm KPI
            for line in record.kpi_line_ids:
                if not line.actual_score or line.actual_score <= 0:
                    raise ValidationError(
                        _("Vui lòng chấm điểm KPI cho nhân viên %s trước khi phê duyệt!") % line.member_id.name)

            # Tự động chốt KPI
            record.kpi_line_ids.write({'is_finalized': True})
            record.state = '1_done'
            record.task_state_kpi = 'done'

    def action_reject(self):
        """Chờ duyệt -> Từ chối về Đang xử lý"""
        for record in self:
            record.state = '01_in_progress'
            record.task_state_kpi = 'in_progress'

    def action_cancel(self):
        """Hủy nhiệm vụ"""
        for record in self:
            record.state = '1_canceled'
            record.task_state_kpi = 'canceled'

#TODO kiểm tra lỗi Thêm option mới vào selection 'state'
    state = fields.Selection(
        selection_add=[('new', 'Mới')],
        ondelete={'new': 'set default'}
    )

# sử dụng cho ẩn/hiện nút chức năng
    is_assignee = fields.Boolean(compute='_compute_is_assignee_assigner', string="Là xử lý hoặc phối hợp")
    is_assigner = fields.Boolean(compute='_compute_is_assignee_assigner', string="Là người giao việc")

    @api.depends('user_ids', 'collaborator_ids')
    def _compute_is_assignee_assigner(self):
        current_user = self.env.user
        for reg in self:
        # Kiểm tra User hiện tại có thuộc danh sách xử lý chính HOẶC phối hợp không
            is_main = current_user in reg.user_ids
            is_collab = current_user in reg.collaborator_ids
            reg.is_assignee = is_main or is_collab

            reg.is_assigner = (reg.assigner_id == current_user)
