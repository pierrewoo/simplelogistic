from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class BaseModel(models.Model):
    """基础模型，包含创建和更新信息"""
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created',
        verbose_name='创建人'
    )
    created_at = models.DateTimeField('创建时间', default=timezone.now)


    class Meta:
        abstract = True


class Export(BaseModel):
    """出口表"""
    YEAR_CHOICES = [(str(year), str(year)) for year in range(2020, 2031)]
    MONTH_CHOICES = [
        ('01', '一月'), ('02', '二月'), ('03', '三月'), ('04', '四月'),
        ('05', '五月'), ('06', '六月'), ('07', '七月'), ('08', '八月'),
        ('09', '九月'), ('10', '十月'), ('11', '十一月'), ('12', '十二月')
    ]

    year = models.CharField('年份', max_length=4, choices=YEAR_CHOICES)
    week = models.PositiveIntegerField('周')
    customer_name = models.CharField('客户名称', max_length=200)
    po_no = models.CharField('PO编号', max_length=100)
    article_no = models.CharField('产品编号', max_length=100)
    quantity = models.DecimalField('数量', max_digits=10, decimal_places=2)
    unit_price = models.DecimalField('单价', max_digits=10, decimal_places=2)
    total_price = models.DecimalField('总价', max_digits=12, decimal_places=2)
    customs_invoice_no = models.CharField('海关发票号', max_length=100, blank=True)
    internal_invoice_no = models.CharField('内部发票号', max_length=100, blank=True)
    delivery_note = models.CharField('发货单', max_length=100, blank=True)
    delivery_date = models.DateField('发货日期', null=True, blank=True)
    ct_no = models.CharField('CT号', max_length=100, blank=True)
    bl_no = models.CharField('提单号', max_length=100, blank=True)
    etd = models.DateField('预计离港时间', null=True, blank=True)
    eta = models.DateField('预计到港时间', null=True, blank=True)
    customs_sheet_no = models.CharField('报关单号', max_length=100, blank=True)
    customs_declaration_date = models.DateField('报关日期', null=True, blank=True)
    turnover_in_month = models.CharField('当月营业额月份', max_length=2, choices=MONTH_CHOICES, blank=True)

    class Meta:
        verbose_name = '出口记录'
        verbose_name_plural = '出口记录'
        # ordering = ['-year', '-week']

    def __str__(self):
        return f"{self.customer_name} - {self.po_no} - {self.article_no}"

    def save(self, *args, **kwargs):
        # 自动计算总价
        if self.quantity and self.unit_price:
            self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class Domestic(BaseModel):
    """国内运输表"""
    customer_name = models.CharField('客户名称', max_length=200)
    po_no = models.CharField('PO编号', max_length=100)
    article_no = models.CharField('产品编号', max_length=100)
    quantity = models.DecimalField('数量', max_digits=10, decimal_places=2)
    shipment_time = models.DateField('发货时间')
    departure = models.CharField('出发地', max_length=100)
    destination = models.CharField('目的地', max_length=100)
    ship_distance = models.CharField('运输距离', max_length=100, blank=True)
    arrival_date = models.DateField('到达日期', null=True, blank=True)
    ship_type = models.CharField('运输类型', max_length=100)
    transport_cost = models.DecimalField('运输成本', max_digits=10, decimal_places=2)
    forwarder = models.CharField('货代', max_length=200, blank=True)

    class Meta:
        verbose_name = '国内运输记录'
        verbose_name_plural = '国内运输记录'
        # ordering = ['-shipment_time']

    def __str__(self):
        return f"{self.customer_name} - {self.departure} → {self.destination}"


class Inquiry(BaseModel):
    """询价表"""
    inquiry_date = models.DateField('询价日期')
    customer_name = models.CharField('客户名称', max_length=200)
    product_name = models.CharField('产品名称', max_length=200)
    packing_mode = models.CharField('包装方式', max_length=100)
    packing_size = models.CharField('包装尺寸', max_length=100)
    packing_weight = models.DecimalField('包装重量', max_digits=10, decimal_places=2)
    transport_mode = models.CharField('运输方式', max_length=100)
    transport_condition = models.CharField('运输条件', max_length=200)
    destination = models.CharField('目的地', max_length=100)
    container_category = models.CharField('集装箱类别', max_length=100, blank=True)
    truck_category = models.CharField('卡车类别', max_length=100, blank=True)
    cost_at_qingdao = models.DecimalField('青岛成本', max_digits=10, decimal_places=2, default=0)
    ocean_freight = models.DecimalField('海运费', max_digits=10, decimal_places=2, default=0)
    cost_aboard = models.DecimalField('海外成本', max_digits=10, decimal_places=2, default=0)
    freight_total = models.DecimalField('总运费', max_digits=10, decimal_places=2, default=0)
    supplier_name = models.CharField('供应商名称', max_length=200, blank=True)

    class Meta:
        verbose_name = '询价记录'
        verbose_name_plural = '询价记录'
        # ordering = ['-inquiry_date']

    def __str__(self):
        return f"{self.customer_name} - {self.product_name}"

    def save(self, *args, **kwargs):
        # 自动计算总运费
        self.freight_total = (
                self.cost_at_qingdao +
                self.ocean_freight +
                self.cost_aboard
        )
        super().save(*args, **kwargs)


class BackupPermission(models.Model):
    """
    虚拟模型，仅用于定义备份恢复相关权限。
    该模型不会实际使用，仅用于在 Admin 中提供独立的权限配置入口。
    """
    class Meta:
        verbose_name = '备份恢复权限'
        verbose_name_plural = '备份恢复权限'
        permissions = [
            ("can_backup_restore", "可以执行备份与恢复"),
        ]