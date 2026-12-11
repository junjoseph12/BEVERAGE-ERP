from django.urls import path
from . import views

urlpatterns = [
    # Authentication URLs
    path('', views.login_view, name='login'),
    path('home', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    
    # Branch Management URLs
    path('branches/', views.branch_list, name='branch_list'),
    path('branches/add/', views.branch_add, name='branch_add'),
    path('branches/edit/<int:branch_id>/', views.branch_edit, name='branch_edit'),
    
    path('api/branch/<int:branch_id>/details/', views.branch_details_api, name='branch_details_api'),
    path('api/branch/<int:branch_id>/toggle-status/', views.toggle_branch_status, name='toggle_branch_status'),
    
    # Requisition Management URLs
    path('requisitions/', views.requisition_list, name='requisition_list'),
    path('requisitions/add/', views.requisition_add, name='requisition_add'),
    path('requisitions/view/<int:requisition_id>/', views.requisition_view, name='requisition_view'),
    path('requisitions/review/<int:requisition_id>/', views.requisition_review, name='requisition_review'),
    
    # Purchase Order Management URLs
    path('purchase-orders/', views.purchase_order_list, name='purchase_order_list'),
    path('purchase-orders/add/', views.purchase_order_add, name='purchase_order_add'),
    path('purchase-orders/view/<int:po_id>/', views.purchase_order_view, name='purchase_order_view'),
    path('purchase-orders/edit/<int:po_id>/', views.purchase_order_edit, name='purchase_order_edit'),
    path('purchase-orders/update-status/<int:po_id>/', views.purchase_order_update_status, name='purchase_order_update_status'),
    
    # Inventory Management URLs
    path('inventory/', views.inventory_list, name='inventory_list'),
    path('inventory/update/<int:inventory_id>/', views.inventory_update, name='inventory_update'),
    path('inventory/add/', views.inventory_add, name='inventory_add'),
    
    # Product Management URLs
    path('products/add/', views.product_add, name='product_add'),
    path('products/<int:product_id>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:product_id>/delete/', views.product_delete, name='product_delete'),
    
    # API Endpoints for AJAX calls
    path('api/requisition/<int:requisition_id>/items/', views.get_requisition_items, name='get_requisition_items'),
    path('api/product/<int:product_id>/details/', views.get_product_details, name='get_product_details'),
    
    # Modal-specific API endpoints
    path('api/requisition/<int:requisition_id>/modal-review/', views.requisition_modal_review, name='requisition_modal_review'),
    path('api/requisition/<int:requisition_id>/submit-review/', views.submit_requisition_review, name='submit_requisition_review'),
    path('api/requisition/<int:requisition_id>/modal-view/', views.requisition_modal_view, name='requisition_modal_view'),
        
    path('api/products/<int:product_id>/activate/', views.product_activate, name='product_activate'),
    path('api/products/<int:product_id>/deactivate/', views.product_deactivate, name='product_deactivate'),
    
    # Purchase Order Quote APIs
    path('api/purchase-order/<int:po_id>/quotes/', views.get_purchase_order_quotes, name='get_purchase_order_quotes'),
    path('api/purchase-order/<int:po_id>/select-supplier/', views.select_supplier_for_po, name='select_supplier_for_po'),
]
