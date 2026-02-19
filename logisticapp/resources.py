from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, DateWidget, DecimalWidget
from .models import Export, Domestic, Inquiry
from django.contrib.auth.models import User


class CreatedByResource(resources.ModelResource):
    def before_import_row(self, row, **kwargs):
        # 在资源的before_import_row中添加created_by
        request = kwargs.get('request')
        if request and request.user and 'created_by' in [f.name for f in self._meta.model._meta.fields]:
            row['created_by'] = request.user.username


class ExportResource(CreatedByResource):
    """Export模型导入导出资源"""
    created_by = fields.Field(
        column_name='created_by',
        attribute='created_by',
        widget=ForeignKeyWidget(User, 'username')
    )

    class Meta:
        model = Export
        skip_unchanged = True
        report_skipped = True
        import_id_fields = []
        exclude = ('id',)
        export_order = [
            'year', 'week', 'customer_name', 'po_no', 'article_no',
            'quantity', 'unit_price', 'total_price', 'customs_invoice_no',
            'internal_invoice_no', 'delivery_note', 'delivery_date',
            'ct_no', 'bl_no', 'etd', 'eta', 'customs_sheet_no',
            'customs_declaration_date', 'turnover_in_month',
            'created_by', 'created_at'
        ]


class DomesticResource(CreatedByResource):
    """Domestic模型导入导出资源"""
    created_by = fields.Field(
        column_name='created_by',
        attribute='created_by',
        widget=ForeignKeyWidget(User, 'username')
    )

    class Meta:
        model = Domestic
        skip_unchanged = True
        report_skipped = True
        import_id_fields = []
        exclude = ('id',)
        export_order = [
            'customer_name', 'po_no', 'article_no', 'quantity',
            'shipment_time', 'departure', 'destination', 'ship_distance',
            'arrival_date', 'ship_type', 'transport_cost', 'forwarder',
            'created_by', 'created_at',
        ]


class InquiryResource(CreatedByResource):
    """Inquiry模型导入导出资源"""
    created_by = fields.Field(
        column_name='created_by',
        attribute='created_by',
        widget=ForeignKeyWidget(User, 'username')
    )

    class Meta:
        model = Inquiry
        skip_unchanged = True
        report_skipped = True
        import_id_fields = []
        exclude = ('id',)
        export_order = [
            'inquiry_date', 'customer_name', 'product_name', 'packing_mode',
            'packing_size', 'packing_weight', 'transport_mode',
            'transport_condition', 'destination', 'container_category',
            'truck_category', 'cost_at_qingdao', 'ocean_freight',
            'cost_aboard', 'freight_total', 'supplier_name',
            'created_by', 'created_at'
        ]
