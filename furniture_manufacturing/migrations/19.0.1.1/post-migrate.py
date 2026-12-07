def migrate(cr, version):
    # Timber stock entries that existed before the manual-entry feature were
    # all created from validated PO receipts: their stock is already in.
    cr.execute("""
        UPDATE furniture_raw_material_stock
           SET state = 'done',
               source = CASE WHEN purchase_order_id IS NULL
                             THEN 'manual' ELSE 'purchase' END
    """)
