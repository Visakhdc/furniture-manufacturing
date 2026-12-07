{
    "name": "Furniture Manufacturing",
    "version": "19.0.1.1",
    "depends": ["base", "mail", "product", "stock", "purchase", "purchase_stock", "sale"],
    "data": [
        "security/ir.model.access.csv",
        "views/furniture_manufacturing_views.xml",
        "views/raw_material_stock_sequence.xml",
        "views/raw_material_stock_views.xml",
        "views/product_template_views.xml",
        "views/finished_goods_views.xml",
        "views/purchase_and_sale_views_inherit.xml",
        "views/worker_payment_views.xml",
        "views/report_views.xml",
        "report/furniture_report_templates.xml",
    ],
    'assets': {
        'web.assets_backend': [
            'furniture_manufacturing/static/src/scss/wood_stock_list.scss',
        ],
    },
    "installable": True,
    "license": "LGPL-3",
}