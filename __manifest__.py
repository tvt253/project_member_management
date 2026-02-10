{
    'name': 'Project Member Management',
    'version': '18.0.1.0.0',
    'category': 'Project',
    'summary': 'Phân quyền dự án và nhiệm vụ nâng cao',
    'depends': ['project', 'hr'],
    'data': [
        #'security/project_task_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        # 'data/task_type_data.xml',
        # 'views/project_task_type.xml',
        'views/project_project_views.xml',
        'views/project_task_views.xml',
        'views/wizard_report_views.xml',
        # 'views/hide_default_menus.xml',
        'views/menu_items.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'project_member_management/static/src/css/task_custom.css',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}