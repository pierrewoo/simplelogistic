# Register your models here.
from django.contrib import admin
from django.contrib.auth.decorators import permission_required
from django.shortcuts import render, redirect
from django.urls import path
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
import os
# import subprocess
from django.conf import settings

# Import models and resources
from django.contrib.auth.models import User
from import_export import admin as import_export_admin
from import_export.formats import base_formats
from .models import Export, Domestic, Inquiry
from .resources import ExportResource, DomesticResource, InquiryResource

# # Dropdown filters
# from django_admin_listfilter_dropdown.filters import  DropdownFilter
# from rangefilter.filters import DateRangeFilter


# 备份恢复视图函数
@permission_required('logisticapp.can_backup_restore', raise_exception=True)
def backup_view(request):
    """创建备份"""
    if request.method == 'POST':
        # 执行备份命令
        try:
            # 直接执行SQLite数据库备份
            import sqlite3
            import datetime
            import os

            # 获取项目根目录
            current_dir = os.path.abspath(__file__)
            project_root = os.path.dirname(os.path.dirname(current_dir))

            # 源数据库文件
            db_path = os.path.join(project_root, 'db.sqlite3')

            # 目标备份文件
            timestamp = datetime.datetime.now().strftime('%Y-%m-%d-%H%M%S')
            backup_filename = f'{timestamp}-{os.environ.get("COMPUTERNAME", "localhost")}-sqlite3'
            backup_dir = os.path.join(project_root, 'backups')
            os.makedirs(backup_dir, exist_ok=True)
            backup_path = os.path.join(backup_dir, backup_filename)

            # 检查源数据库文件是否存在
            if not os.path.exists(db_path):
                messages.error(request, f'备份失败：数据库文件不存在：{db_path}')
                return redirect('admin:list_backups')

            # 执行SQLite备份
            conn = sqlite3.connect(db_path)
            with open(backup_path, 'wb') as f:
                for line in conn.iterdump():
                    f.write((line + '\n').encode('utf-8'))
            conn.close()

            # 验证备份文件是否创建成功
            if os.path.exists(backup_path) and os.path.getsize(backup_path) > 0:
                messages.success(request, f'备份成功！备份文件：{backup_filename}')
            else:
                messages.error(request, '备份失败：备份文件创建失败')
        except Exception as e:
            messages.error(request, f'备份失败：{str(e)}')
            import traceback
            messages.error(request, f'错误详情：{traceback.format_exc()}')

        return redirect('admin:list_backups')

    return render(request, 'admin/backup_form.html', {
        'title': _('创建备份'),
    })


@permission_required('logisticapp.can_backup_restore', raise_exception=True)
def restore_view(request):
    """恢复备份"""
    # 获取备份文件列表
    backup_files = _get_backup_files()

    if request.method == 'POST':
        backup_file = request.POST.get('backup_file')
        if backup_file:
            try:
                # 直接执行SQLite数据库恢复
                import sqlite3
                import os
                import shutil

                # 获取项目根目录
                current_dir = os.path.abspath(__file__)
                project_root = os.path.dirname(os.path.dirname(current_dir))

                # 备份文件路径
                backup_file_path = os.path.join(project_root, 'backups', backup_file)

                # 目标数据库文件
                db_path = os.path.join(project_root, 'db.sqlite3')

                # 检查备份文件是否存在
                if not os.path.exists(backup_file_path):
                    messages.error(request, f'恢复失败：备份文件不存在：{backup_file_path}')
                    return redirect('admin:list_backups')

                # 从备份文件恢复数据库 - 支持多种备份文件格式
                try:
                    import sqlite3
                    import os

                    # 检测备份文件格式
                    is_sqlite_db = False
                    is_sql_text = False

                    # 检查文件大小和前几个字节，判断是否为SQLite数据库文件
                    if os.path.getsize(backup_file_path) > 100:
                        with open(backup_file_path, 'rb') as f:
                            header = f.read(16)
                            if header == b'SQLite format 3\x00':
                                is_sqlite_db = True

                    # 检查是否为SQL文本文件
                    if not is_sqlite_db:
                        try:
                            with open(backup_file_path, 'r', encoding='utf-8', errors='replace') as f:
                                # 读取前几行进行检查，而不仅仅是第一行
                                for i in range(5):  # 读取前5行
                                    line = f.readline()
                                    if not line:
                                        break
                                    if any(keyword in line for keyword in
                                           ['CREATE TABLE', 'INSERT INTO', 'PRAGMA', 'BEGIN TRANSACTION', 'COMMIT']):
                                        is_sql_text = True
                                        break
                        except Exception as e:
                            # 记录错误但继续执行
                            import traceback
                            print(f"Error reading backup file: {traceback.format_exc()}")
                            pass

                    # 根据文件格式选择恢复方法
                    if is_sqlite_db:
                        # 方式1：使用SQLite的ATTACH DATABASE功能来复制数据
                        conn = sqlite3.connect(db_path)
                        cursor = conn.cursor()

                        # 附加备份数据库
                        cursor.execute(f"ATTACH DATABASE '{backup_file_path}' AS backup_db")

                        # 获取所有表
                        cursor.execute("SELECT name FROM backup_db.sqlite_master WHERE type='table';")
                        tables = cursor.fetchall()

                        # 禁用外键约束
                        cursor.execute("PRAGMA foreign_keys = OFF")

                        # 开始事务
                        cursor.execute("BEGIN TRANSACTION")

                        try:
                            # 复制每个表的数据
                            for (table_name,) in tables:
                                if table_name == 'sqlite_sequence':
                                    # 跳过系统表
                                    continue

                                # 获取备份表的字段列表
                                cursor.execute(f"PRAGMA table_info(backup_db.{table_name})")
                                backup_columns = [column[1] for column in cursor.fetchall()]

                                # 获取目标表的字段列表
                                cursor.execute(f"PRAGMA table_info({table_name})")
                                target_columns = [column[1] for column in cursor.fetchall()]

                                # 找出两个表共有的字段
                                common_columns = [col for col in backup_columns if col in target_columns]

                                if common_columns:
                                    # 构建字段列表字符串
                                    columns_str = ', '.join(common_columns)

                                    # 删除目标表中的数据
                                    cursor.execute(f"DELETE FROM {table_name}")

                                    # 从备份表复制数据到目标表，使用显式字段列表
                                    cursor.execute(
                                        f"INSERT INTO {table_name} ({columns_str}) SELECT {columns_str} FROM backup_db.{table_name}")
                                else:
                                    # 如果没有共同字段，跳过该表
                                    print(f"警告：表 {table_name} 没有共同字段，跳过恢复")

                            # 提交事务
                            conn.commit()
                            messages.success(request, f'恢复成功！使用SQLite ATTACH功能从备份文件：{backup_file}')
                        except Exception as e:
                            # 回滚事务
                            conn.rollback()
                            raise e
                        finally:
                            # 重新启用外键约束
                            cursor.execute("PRAGMA foreign_keys = ON")

                            # 分离备份数据库
                            cursor.execute("DETACH DATABASE backup_db")

                            # 关闭连接
                            conn.close()
                    elif is_sql_text:
                        # 方式2：使用SQL脚本执行
                        conn = sqlite3.connect(db_path)
                        cursor = conn.cursor()

                        # 禁用外键约束
                        cursor.execute("PRAGMA foreign_keys = OFF")

                        try:
                            # 读取并执行SQL脚本
                            with open(backup_file_path, 'r', encoding='utf-8', errors='replace') as f:
                                sql_script = f.read()

                            # 处理SQL脚本，使其能够处理表已存在的情况
                            # 1. 分割SQL脚本为单独的语句
                            import re
                            statements = re.split(r';\s*$', sql_script, flags=re.MULTILINE)

                            # 2. 首先找出所有CREATE TABLE语句，获取表名
                            table_names = []
                            for statement in statements:
                                stmt = statement.strip().upper()
                                if stmt.startswith('CREATE TABLE '):
                                    # 提取表名
                                    match = re.search(r'CREATE TABLE\s+([^\s(]+)', stmt)
                                    if match:
                                        table_name = match.group(1)
                                        # 去除可能的引号
                                        if table_name.startswith('"') and table_name.endswith('"'):
                                            table_name = table_name[1:-1]
                                        elif table_name.startswith("'") and table_name.endswith("'"):
                                            table_name = table_name[1:-1]
                                        table_names.append(table_name)

                            # 3. 在执行INSERT语句前，先删除所有表中的数据
                            for table_name in table_names:
                                if table_name != 'sqlite_sequence':
                                    try:
                                        cursor.execute(f"DELETE FROM {table_name}")
                                    except Exception as e:
                                        # 如果表不存在，跳过
                                        continue

                            # 4. 逐个执行语句，跳过CREATE TABLE语句中的错误和事务语句
                            for statement in statements:
                                statement = statement.strip()
                                if not statement:
                                    continue

                                # 跳过事务语句，因为我们已经在一个事务中
                                stmt_upper = statement.upper()
                                if stmt_upper.startswith('BEGIN TRANSACTION') or stmt_upper.startswith(
                                        'BEGIN') or stmt_upper.startswith('COMMIT') or stmt_upper.startswith(
                                        'ROLLBACK'):
                                    continue

                                try:
                                    cursor.execute(statement)
                                except sqlite3.OperationalError as e:
                                    # 跳过表已存在的错误
                                    if 'already exists' in str(e):
                                        continue
                                    # 其他错误仍然抛出
                                    raise
                                except sqlite3.IntegrityError as e:
                                    # 跳过唯一约束错误
                                    if 'UNIQUE constraint failed' in str(e):
                                        continue
                                    # 其他错误仍然抛出
                                    raise

                            conn.commit()
                            messages.success(request, f'恢复成功！使用SQL脚本执行从备份文件：{backup_file}')
                        except Exception as e:
                            # 回滚事务
                            conn.rollback()
                            raise e
                        finally:
                            # 重新启用外键约束
                            cursor.execute("PRAGMA foreign_keys = ON")
                            conn.close()
                    else:
                        # 无法识别的文件格式
                        raise Exception('备份文件不是有效的SQLite数据库文件或SQL文本文件')
                except Exception as e:
                    # 所有方式都失败，显示错误信息
                    messages.error(request, f'恢复失败：{str(e)}')
                    import traceback
                    messages.error(request, f'错误详情：{traceback.format_exc()}')

                    # 提供解决方案建议
                    messages.error(request,
                                   '提示：请确保备份文件是有效的SQLite数据库文件或SQL文本文件，或尝试使用命令行工具执行恢复。')

                    return redirect('admin:list_backups')
            except Exception as e:
                messages.error(request, f'恢复失败：{str(e)}')
                import traceback
                messages.error(request, f'错误详情：{traceback.format_exc()}')

            return redirect('admin:list_backups')

    return render(request, 'admin/restore_form.html', {
        'title': _('恢复备份'),
        'backup_files': backup_files,
    })


@permission_required('logisticapp.can_backup_restore', raise_exception=True)
def list_backups_view(request):
    """列出备份文件"""
    backup_files = _get_backup_files()

    return render(request, 'admin/list_backups.html', {
        'title': _('备份文件列表'),
        'backup_files': backup_files,
    })


@permission_required('logisticapp.can_backup_restore', raise_exception=True)
def backup_restore_view(request):
    """备份恢复管理主页面"""
    return render(request, 'admin/backup_restore.html', {
        'title': _('备份恢复管理'),
    })


def _get_backup_files():
    """获取备份文件列表"""
    backup_files = []
    try:
        # 获取项目根目录（logistics_tracking目录）
        current_dir = os.path.abspath(__file__)
        # 路径：logisticapp/admin.py -> ../ -> ../ -> logistics_tracking目录
        project_root = os.path.dirname(os.path.dirname(current_dir))

        # 备份文件存放目录
        backup_dir = os.path.join(project_root, 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        # 遍历目录，查找备份文件
        if os.path.exists(backup_dir):
            for file in os.listdir(backup_dir):
                # 查找所有备份文件，包括.sqlite3结尾的文件
                if (file.endswith('.sqlite3') and ('-' in file)) or file.endswith('-sqlite3'):
                    file_path = os.path.join(backup_dir, file)
                    file_size = os.path.getsize(file_path)
                    file_mtime = os.path.getmtime(file_path)

                    # 格式化文件大小
                    size_str = _format_file_size(file_size)

                    backup_files.append({
                        'name': file,
                        'size': size_str,
                        'mtime': file_mtime,
                        'path': file_path
                    })

        # 按修改时间排序，最新的在前
        backup_files.sort(key=lambda x: x['mtime'], reverse=True)
    except Exception as e:
        # 捕获错误但不影响功能
        pass

    return backup_files


def _format_file_size(size):
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


# 创建一个自定义的AdminSite子类
from django.contrib.admin.sites import AdminSite
from django.urls import reverse


class CustomAdminSite(AdminSite):
    def each_context(self, request):
        context = super().each_context(request)
        # 添加备份恢复功能的链接
        try:
            if request.user.is_authenticated and request.user.has_perm('logisticapp.can_backup_restore'):
                # 确保backup_restore视图存在
                backup_restore_url = reverse('admin:backup_restore')
                context['backup_restore_url'] = backup_restore_url
                # 打印调试信息
                print(f"Backup restore URL: {backup_restore_url}")
                print(f"User authenticated: {request.user.is_authenticated}")
        except Exception as e:
            # 打印错误信息
            print(f"Error adding backup_restore_url: {str(e)}")
        return context


# 创建自定义AdminSite实例
admin_site = CustomAdminSite(name='admin')


# 定义模型管理类
class BaseAdmin(import_export_admin.ImportExportModelAdmin):
    """基础Admin类，添加创建人/时间自动填充"""
    list_per_page = 20
    # date_hierarchy = 'created_at'
    formats = [base_formats.XLSX, base_formats.CSV]

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = super().get_readonly_fields(request, obj)
        if obj:  # 编辑时显示创建信息为只读
            return readonly_fields + ('created_by', 'created_at')
        return readonly_fields

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj:  # 编辑时添加创建信息字段集
            fieldsets += (
                ('系统信息', {
                    'fields': ('created_by', 'created_at'),
                    'classes': ('collapse',)
                }),
            )
        return fieldsets

    def save_model(self, request, obj, form, change):
        if not obj.pk:  # 新建
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)




def MultiFieldFilterFactory(fields_config, title):
    """
    工厂函数，返回一个支持多字段组合搜索的 SimpleListFilter 子类。
    fields_config: 字段配置列表，每个元素为字典，包含：
        - name: 字段名（用于查询）
        - type: 搜索类型，可选 'contains'（模糊匹配）、'range'（范围）、'exact'（精确）
        - label: 显示标签（可选）
    """
    # 捕获局部变量
    config = fields_config
    
    # 使用 type 动态创建类
    def lookups(self, request, model_admin):
        # 返回一个虚拟选项，确保过滤器显示
        return (('dummy', 'dummy'),)
    
    def has_output(self):
        return True
    
    def queryset(self, request, queryset):
        # 遍历配置，根据参数过滤
        for field in config:
            field_name = field['name']
            field_type = field.get('type', 'contains')
            if field_type == 'contains':
                value = request.GET.get(f"{field_name}__icontains")
                if value and value.strip():  # 忽略空字符串
                    queryset = queryset.filter(**{f"{field_name}__icontains": value})
            elif field_type == 'range':
                gte_value = request.GET.get(f"{field_name}__gte")
                lte_value = request.GET.get(f"{field_name}__lte")
                # 忽略空字符串
                if gte_value and gte_value.strip():
                    gte_valid = gte_value
                else:
                    gte_valid = None
                if lte_value and lte_value.strip():
                    lte_valid = lte_value
                else:
                    lte_valid = None
                # 验证日期格式，避免无效日期导致错误
                try:
                    if gte_valid and lte_valid:
                        queryset = queryset.filter(**{f"{field_name}__gte": gte_valid, f"{field_name}__lte": lte_valid})
                    elif gte_valid:
                        queryset = queryset.filter(**{f"{field_name}__gte": gte_valid})
                    elif lte_valid:
                        queryset = queryset.filter(**{f"{field_name}__lte": lte_valid})
                except (ValueError, TypeError):
                    # 如果日期格式无效，跳过该条件
                    pass
            elif field_type == 'number_range':
                gte_value = request.GET.get(f"{field_name}__gte")
                lte_value = request.GET.get(f"{field_name}__lte")
                # 忽略空字符串
                if gte_value and gte_value.strip():
                    gte_valid = gte_value
                else:
                    gte_valid = None
                if lte_value and lte_value.strip():
                    lte_valid = lte_value
                else:
                    lte_valid = None
                # 尝试转换为数字，若无效则跳过
                try:
                    if gte_valid is not None:
                        gte_num = float(gte_valid)
                    else:
                        gte_num = None
                    if lte_valid is not None:
                        lte_num = float(lte_valid)
                    else:
                        lte_num = None
                except (ValueError, TypeError):
                    # 数字格式无效，跳过该条件
                    continue
                # 应用过滤
                if gte_num is not None and lte_num is not None:
                    queryset = queryset.filter(**{f"{field_name}__gte": gte_num, f"{field_name}__lte": lte_num})
                elif gte_num is not None:
                    queryset = queryset.filter(**{f"{field_name}__gte": gte_num})
                elif lte_num is not None:
                    queryset = queryset.filter(**{f"{field_name}__lte": lte_num})
            # 其他类型可扩展
        return queryset
    
    # 构建类属性
    attrs = {
        'title': title,
        'parameter_name': '_'.join([cfg['name'] for cfg in config]),  # 生成唯一参数前缀
        'lookups': lookups,
        'has_output': has_output,
        'queryset': queryset,
        'template': 'admin/multi_field_filter.html',
        'fields_config': config,  # 传递给模板
    }
    
    return type(
        f'MultiFieldFilter_{title}',
        (admin.SimpleListFilter,),
        attrs
    )

# 多字段组合搜索示例（客户名称、发货日期、总价）
ExportSideFilter = MultiFieldFilterFactory([
    {'name': 'customer_name', 'type': 'contains', 'label': '客户名称'},
    {'name': 'delivery_date', 'type': 'range', 'label': '发货日期'},
    {'name': 'total_price', 'type': 'number_range', 'label': '总价'},
    {'name': 'week', 'type': 'number_range', 'label': '周数'},
], 'Export Filter')



# 注册Export模型
class ExportAdmin(BaseAdmin):
    resource_class = ExportResource

    list_display = (
        'id', 'customer_name', 'po_no', 'article_no', 'quantity',
        'total_price', 'delivery_date', 'etd', 'eta',
        'created_at'
    )

    list_filter = (
        ExportSideFilter,
    )

    # search_fields = (
    #     'customer_name', 'po_no', 'article_no',
    #     'customs_invoice_no', 'bl_no'
    # )

    fieldsets = (
        ('基本信息', {
            'fields': (
                'year', 'week', 'customer_name', 'po_no', 'article_no',
                ('quantity', 'unit_price', 'total_price'),
            )
        }),
        ('发票信息', {
            'fields': (
                'customs_invoice_no', 'internal_invoice_no',
                'delivery_note', 'delivery_date',
            )
        }),
        ('运输信息', {
            'fields': (
                'ct_no', 'bl_no', 'etd', 'eta',
            )
        }),
        ('报关信息', {
            'fields': (
                'customs_sheet_no', 'customs_declaration_date',
                'turnover_in_month',
            )
        }),
    )

    actions = ['export_selected']

    def get_readonly_fields(self, request, obj=None):
        return super().get_readonly_fields(request, obj) + ('total_price', )


# 多字段组合搜索示例（客户名称、发货日期、总价）
DomesticSideFilter = MultiFieldFilterFactory([
    {'name': 'customer_name', 'type': 'contains', 'label': '客户名称'},
    {'name': 'arrival_date', 'type': 'range', 'label': '到达日期'},
    {'name': 'shipment_time', 'type': 'range', 'label': '发货时间'},
    {'name': 'ship_type', 'type': 'contains', 'label': '运输类型'},
], 'Domestic Filter')

# 注册Domestic模型
class DomesticAdmin(BaseAdmin):
    resource_class = DomesticResource

    list_display = (
        'id', 'customer_name', 'po_no', 'article_no',
        'departure', 'destination', 'shipment_time',
        'arrival_date', 'transport_cost', 'created_at'
    )

    list_filter = (
        DomesticSideFilter,
    )

    # search_fields = (
    #     'customer_name', 'po_no', 'article_no',
    #     'forwarder'
    # )

    fieldsets = (
        ('订单信息', {
            'fields': (
                'customer_name', 'po_no', 'article_no', 'quantity',
            )
        }),
        ('运输信息', {
            'fields': (
                'shipment_time', 'departure', 'destination',
                'ship_distance', 'arrival_date', 'ship_type',
            )
        }),
        ('成本信息', {
            'fields': (
                'transport_cost', 'forwarder',
            )
        }),
    )


# 多字段组合搜索示例（客户名称、发货日期、总价）
InquirySideFilter = MultiFieldFilterFactory([
    {'name': 'customer_name', 'type': 'contains', 'label': '客户名称'},
    {'name': 'inquiry_date', 'type': 'range', 'label': '询价日期'},
    {'name': 'freight_total', 'type': 'number_range', 'label': '总费用'},
    {'name': 'supplier_name', 'type': 'contains', 'label': '供应商名称'},
], 'Inquiry Filter')

# 注册Inquiry模型
class InquiryAdmin(BaseAdmin):
    resource_class = InquiryResource

    list_display = (
        'id', 'customer_name', 'product_name', 'inquiry_date',
        'transport_mode', 'destination', 'freight_total',
        'created_at'
    )


    # search_fields = (
    #     'customer_name', 'product_name', 'supplier_name'
    # )

    list_filter = (
        InquirySideFilter,
    )

    fieldsets = (
        ('询价基本信息', {
            'fields': (
                'inquiry_date', 'customer_name', 'product_name',
                'supplier_name',
            )
        }),
        ('产品信息', {
            'fields': (
                'packing_mode', 'packing_size', 'packing_weight',
            )
        }),
        ('运输要求', {
            'fields': (
                'transport_mode', 'transport_condition',
                'destination', 'container_category', 'truck_category',
            )
        }),
        ('成本明细', {
            'fields': (
                ('cost_at_qingdao', 'ocean_freight', 'cost_aboard'),
                'freight_total',
            )
        }),
    )


# 注册模型
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import Group

# 注册User和Group模型
admin_site.register(User, UserAdmin)
admin_site.register(Group, GroupAdmin)

# 注册自定义模型
admin_site.register(Export, ExportAdmin)
admin_site.register(Domestic, DomesticAdmin)
admin_site.register(Inquiry, InquiryAdmin)

# 添加自定义URL
from django.urls import path


def get_admin_urls():
    from django.contrib.admin.sites import AdminSite
    # 获取默认的URLs
    urls = super(CustomAdminSite, admin_site).get_urls()
    # 添加自定义备份恢复URL
    custom_urls = [
        path('backup-restore/', backup_restore_view, name='backup_restore'),
        path('backup-restore/backup/', backup_view, name='backup'),
        path('backup-restore/restore/', restore_view, name='restore'),
        path('backup-restore/list-backups/', list_backups_view, name='list_backups'),
    ]
    return custom_urls + urls


# 替换get_urls方法
admin_site.get_urls = get_admin_urls

# 设置站点标题
admin_site.site_header = '物流跟踪管理系统'
admin_site.site_title = '物流跟踪系统'
admin_site.index_title = '系统管理'

# 确保模板目录存在
templates_dir = os.path.join(settings.BASE_DIR, 'logisticapp', 'templates', 'admin')
if not os.path.exists(templates_dir):
    os.makedirs(templates_dir)

# 创建自定义的base.html模板
with open(os.path.join(templates_dir, 'base.html'), 'w', encoding='utf-8') as f:
    f.write('''{% extends "admin/base.html" %}

{% block userlinks %}
    {{ block.super }}
    {% if backup_restore_url %}
    &nbsp;|&nbsp;
    <a href="{{ backup_restore_url }}">备份恢复</a>
    {% endif %}
{% endblock %}
''')

# 确保备份目录存在
if not os.path.exists(os.path.join(settings.BASE_DIR, 'backups')):
    os.makedirs(os.path.join(settings.BASE_DIR, 'backups'), exist_ok=True)

# 覆盖默认的admin.site
admin.site = admin_site
admin.site.enable_nav_sidebar = False
