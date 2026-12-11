from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils import timezone

class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('staff', 'Staff'),
        ('warehouse', 'Warehouse Staff'),
        ('purchasing', 'Purchasing Officer'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='staff')
    phone = models.CharField(max_length=15, blank=True)
    
    def __str__(self):
        return f"{self.username} - {self.get_role_display()}"

class Branch(models.Model):
    branch_id = models.AutoField(primary_key=True)
    branch_name = models.CharField(max_length=100)
    location = models.CharField(max_length=200, blank=True)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    is_active = models.BooleanField(default=True)  
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.branch_name

class Product(models.Model):
    product_id = models.AutoField(primary_key=True)
    product_name = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    current_stock = models.IntegerField(default=0)
    min_stock_level = models.IntegerField(default=10)
    
    def __str__(self):
        return self.product_name

class Supplier(models.Model):
    supplier_id = models.AutoField(primary_key=True)
    supplier_name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    rating = models.IntegerField(default=5, choices=[(i, str(i)) for i in range(1, 6)])  # 1-5 rating
    delivery_time = models.IntegerField(default=7, help_text="Average delivery time in days")
    
    def __str__(self):
        return self.supplier_name

class Requisition(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('under_review', 'Under Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('forwarded', 'Forwarded to Purchasing'),
        ('issued', 'Issued'),
    ]
    
    regulation_id = models.AutoField(primary_key=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='requisitions')
    date_needed = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True)
    
    # New fields for tracking review actions
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_requisitions')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    
    # Specific action tracking fields
    is_approved = models.BooleanField(default=False)
    is_rejected = models.BooleanField(default=False)
    is_forwarded = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    forwarded_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Requisition {self.regulation_id}"
    
    def save(self, *args, **kwargs):
        # Update specific action fields based on status
        if self.status == 'approved' and not self.is_approved:
            self.is_approved = True
            self.approved_at = timezone.now()
            self.is_rejected = False
            self.is_forwarded = False
        elif self.status == 'rejected' and not self.is_rejected:
            self.is_rejected = True
            self.rejected_at = timezone.now()
            self.is_approved = False
            self.is_forwarded = False
        elif self.status == 'forwarded' and not self.is_forwarded:
            self.is_forwarded = True
            self.forwarded_at = timezone.now()
            self.is_approved = False
            self.is_rejected = False
        
        # Set reviewed_by and reviewed_at when status changes from pending/under_review
        if self.status in ['approved', 'rejected', 'forwarded'] and not self.reviewed_at:
            self.reviewed_at = timezone.now()
            
        super().save(*args, **kwargs)

class ResolutionTFEM(models.Model):
    item_id = models.AutoField(primary_key=True)
    quantity = models.IntegerField()
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"Resolution {self.item_id}"

class PurchaseOrder(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('quotes_requested', 'Quotes Requested'),
        ('quotes_received', 'Quotes Received'),
        ('supplier_selected', 'Supplier Selected'),
        ('sent', 'Sent to Supplier'),
        ('confirmed', 'Confirmed'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    po_id = models.AutoField(primary_key=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    regulation = models.ForeignKey(Requisition, on_delete=models.CASCADE)
    prepared_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='purchase_orders')
    selected_supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, null=True, blank=True, related_name='selected_orders')
    created_at = models.DateTimeField(auto_now_add=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    expected_delivery = models.DateField(null=True, blank=True)
    
    def __str__(self):
        return f"PO {self.po_id}"
    
    @property
    def supplier(self):
        """Alias for backward compatibility - use selected_supplier in code"""
        return self.selected_supplier

class SupplierQuote(models.Model):
    quote_id = models.AutoField(primary_key=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='quotes')
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
    quote_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quote_notes = models.TextField(blank=True)
    is_selected = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Quote {self.quote_id} from {self.supplier.supplier_name}"

class POTFEM(models.Model):
    po_item_id = models.AutoField(primary_key=True)
    quantity = models.IntegerField()
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    
    def __str__(self):
        return f"PO Item {self.po_item_id}"

class Delivery(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('partial', 'Partial'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    delivery_id = models.AutoField(primary_key=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='deliveries')
    delivered_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)
    
    def __str__(self):
        return f"Delivery {self.delivery_id}"

class DeliveryTFEM(models.Model):
    delivery_item_id = models.AutoField(primary_key=True)
    delivered_quantity = models.IntegerField()
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"Delivery Item {self.delivery_item_id}"

class Inventory(models.Model):
    inventory_id = models.AutoField(primary_key=True)
    current_stock = models.IntegerField(default=0)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"Inventory {self.inventory_id} - {self.product}"
    
    class Meta:
        unique_together = ['branch', 'product']

class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('requisition_approved', 'Requisition Approved'),
        ('requisition_rejected', 'Requisition Rejected'),
        ('requisition_forwarded', 'Requisition Forwarded'),
        ('po_created', 'Purchase Order Created'),
        ('quotes_requested', 'Quotes Requested'),
        ('quotes_received', 'Quotes Received'),
        ('supplier_selected', 'Supplier Selected'),
        ('stock_low', 'Low Stock Alert'),
    ]
    
    notification_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_id = models.IntegerField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Notification for {self.user.username} - {self.title}"
