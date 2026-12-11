from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Branch, Product, Supplier, Requisition, ResolutionTFEM, PurchaseOrder, POTFEM, Delivery, DeliveryTFEM, Inventory, SupplierQuote, Notification

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_superuser')
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Information', {
            'fields': ('role', 'phone')
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Additional Information', {
            'fields': ('role', 'phone', 'email', 'first_name', 'last_name')
        }),
    )

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('branch_id', 'branch_name', 'location', 'contact_person', 'phone', 'is_active')
    list_filter = ('is_active',)
    list_editable = ('is_active',)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('product_id', 'product_name', 'category', 'current_stock', 'min_stock_level')
    list_filter = ('category',)
    search_fields = ('product_name', 'category')

@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('supplier_id', 'supplier_name', 'contact_person', 'phone', 'email', 'rating', 'delivery_time')
    list_filter = ('rating',)
    search_fields = ('supplier_name', 'contact_person', 'email')

@admin.register(Requisition)
class RequisitionAdmin(admin.ModelAdmin):
    list_display = ('regulation_id', 'branch', 'requested_by', 'status', 'date_needed', 'created_at')
    list_filter = ('status', 'branch', 'created_at')
    readonly_fields = ('created_at', 'updated_at', 'reviewed_at', 'approved_at', 'rejected_at', 'forwarded_at')
    search_fields = ('regulation_id', 'branch__branch_name', 'requested_by__username')

# Inline for requisition items
class ResolutionTFEMInline(admin.TabularInline):
    model = ResolutionTFEM
    extra = 1

# Inline for supplier quotes
class SupplierQuoteInline(admin.TabularInline):
    model = SupplierQuote
    extra = 0
    readonly_fields = ('submitted_at',)
    can_delete = False

# Inline for purchase order items
class POTFEMInline(admin.TabularInline):
    model = POTFEM
    extra = 1

@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ('po_id', 'get_selected_supplier', 'regulation', 'status', 'total_amount', 'created_at', 'prepared_by')
    list_filter = ('status', 'selected_supplier', 'created_at')
    search_fields = ('po_id', 'regulation__regulation_id', 'selected_supplier__supplier_name')
    readonly_fields = ('created_at',)
    inlines = [SupplierQuoteInline, POTFEMInline]
    
    def get_selected_supplier(self, obj):
        return obj.selected_supplier.supplier_name if obj.selected_supplier else "No supplier selected"
    get_selected_supplier.short_description = 'Selected Supplier'
    
    def get_quotes_count(self, obj):
        return obj.quotes.count()
    get_quotes_count.short_description = 'Quotes Count'

# Inline for delivery items
class DeliveryTFEMInline(admin.TabularInline):
    model = DeliveryTFEM
    extra = 1

@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ('delivery_id', 'purchase_order', 'status', 'delivered_at', 'received_by')
    list_filter = ('status', 'delivered_at')
    inlines = [DeliveryTFEMInline]

@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ('inventory_id', 'branch', 'product', 'current_stock')
    list_filter = ('branch', 'product__category')
    search_fields = ('branch__branch_name', 'product__product_name')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('notification_id', 'user', 'notification_type', 'title', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('user__username', 'title', 'message')
    readonly_fields = ('created_at',)
    list_editable = ('is_read',)

# Register other models without custom admin classes
admin.site.register(ResolutionTFEM)
admin.site.register(POTFEM)
admin.site.register(DeliveryTFEM)
admin.site.register(SupplierQuote)
