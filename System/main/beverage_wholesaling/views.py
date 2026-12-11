from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q, Sum
from django.core.paginator import Paginator
import json
from django.http import JsonResponse
from .models import (
    Branch, Requisition, PurchaseOrder, Product, Supplier, 
    ResolutionTFEM, POTFEM, Inventory, CustomUser, Notification
)
from .forms import (
    CustomUserCreationForm, LoginForm, BranchForm, RequisitionForm, 
    PurchaseOrderForm, InventoryForm, ProductForm
)
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout

def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Account created successfully! Welcome, {user.username}.')
            return redirect('home')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'inventory/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}!')
                next_url = request.GET.get('next', 'home')
                return redirect(next_url)
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    
    return render(request, 'inventory/login.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')

@login_required
def home(request):
    user = request.user
    context = {
        'user_role': user.get_role_display(),
        'recent_activity': get_recent_activity(user),
    }
    
    # Role-specific data
    if user.role == 'staff':
        context.update(get_staff_dashboard_data(user))
    elif user.role == 'warehouse':
        context.update(get_warehouse_dashboard_data(user))
    elif user.role == 'purchasing':
        context.update(get_purchasing_dashboard_data(user))
    
    return render(request, 'inventory/home.html', context)

def get_staff_dashboard_data(user):
    """Get dashboard data specific to staff role"""
    my_requisitions = Requisition.objects.filter(requested_by=user)
    return {
        'my_requisitions_count': my_requisitions.count(),
        'pending_requisitions_count': my_requisitions.filter(status='pending').count(),
        'approved_requisitions_count': my_requisitions.filter(is_approved=True).count(),
        'rejected_requisitions_count': my_requisitions.filter(is_rejected=True).count(),
        'forwarded_requisitions_count': my_requisitions.filter(is_forwarded=True).count(),
        'total_products': Product.objects.count(),
    }

def get_warehouse_dashboard_data(user):
    """Get dashboard data specific to warehouse staff role"""
    return {
        'pending_requisitions': Requisition.objects.filter(status__in=['pending', 'under_review']).count(),
        'total_products': Product.objects.count(),
        'low_stock_items': Product.objects.filter(current_stock__lt=10).count(),
        'active_branches': Branch.objects.count(),
        'approved_requisitions': Requisition.objects.filter(is_approved=True).count(),
    }

def get_purchasing_dashboard_data(user):
    """Get dashboard data specific to purchasing officer role"""
    return {
        'forwarded_requisitions': Requisition.objects.filter(is_forwarded=True).count(),
        'draft_pos_count': PurchaseOrder.objects.filter(status='draft').count(),
        'active_orders': PurchaseOrder.objects.exclude(status__in=['completed', 'cancelled']).count(),
        'pending_delivery_count': PurchaseOrder.objects.filter(status='confirmed').count(),
        'total_products': Product.objects.count(),
    }

def get_recent_activity(user):
    """Get recent activity based on user role"""
    recent_activity = []
    
    if user.role == 'staff':
        requisitions = Requisition.objects.filter(requested_by=user).order_by('-created_at')[:5]
        for req in requisitions:
            recent_activity.append({
                'type': 'requisition',
                'reference': f'REQ{req.regulation_id:03d}',
                'entity': req.branch.branch_name,
                'status': req.get_status_display(),
                'status_class': req.status,
                'date': req.created_at.strftime('%Y-%m-%d')
            })
    
    elif user.role == 'warehouse':
        requisitions = Requisition.objects.filter(status__in=['pending', 'under_review']).order_by('-created_at')[:5]
        for req in requisitions:
            recent_activity.append({
                'type': 'requisition',
                'reference': f'REQ{req.regulation_id:03d}',
                'entity': req.branch.branch_name,
                'status': req.get_status_display(),
                'status_class': req.status,
                'date': req.created_at.strftime('%Y-%m-%d')
            })
    
    elif user.role == 'purchasing':
        purchase_orders = PurchaseOrder.objects.all().order_by('-created_at')[:5]
        for po in purchase_orders:
            recent_activity.append({
                'type': 'purchase_order',
                'reference': f'PO{po.po_id:03d}',
                'entity': po.supplier.supplier_name,
                'status': po.get_status_display(),
                'status_class': po.status,
                'date': po.created_at.strftime('%Y-%m-%d')
            })
    
    if not recent_activity:
        recent_activity = [
            {'type': 'requisition', 'reference': 'REQ001', 'entity': 'Sample Branch', 
             'status': 'Pending', 'status_class': 'pending', 'date': '2024-01-15'},
        ]
    
    return recent_activity

def create_notification(user, notification_type, title, message, related_id=None):
    """Helper function to create notifications"""
    Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
        related_id=related_id
    )

# BRANCH MANAGEMENT VIEWS
@login_required
def branch_list(request):
    if request.user.role not in ['warehouse', 'purchasing']:
        messages.error(request, 'You do not have permission to view branches.')
        return redirect('home')
    
    branches = Branch.objects.all()
    return render(request, 'inventory/branch_list.html', {'branches': branches})

@login_required
def branch_add(request):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can add branches.')
        return redirect('branch_list')
    
    if request.method == 'POST':
        form = BranchForm(request.POST)
        if form.is_valid():
            branch = form.save()
            messages.success(request, f'Branch "{branch.branch_name}" added successfully!')
            return redirect('branch_list')
    else:
        form = BranchForm()
    
    return render(request, 'inventory/branch_form.html', {'form': form, 'title': 'Add New Branch'})

@login_required
def branch_edit(request, branch_id):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can edit branches.')
        return redirect('branch_list')
    
    branch = get_object_or_404(Branch, branch_id=branch_id)
    if request.method == 'POST':
        form = BranchForm(request.POST, instance=branch)
        if form.is_valid():
            branch = form.save()
            messages.success(request, f'Branch "{branch.branch_name}" updated successfully!')
            return redirect('branch_list')
    else:
        form = BranchForm(instance=branch)
    
    return render(request, 'inventory/branch_form.html', {'form': form, 'title': 'Edit Branch'})

@login_required
def branch_details_api(request, branch_id):
    """API endpoint to get branch details"""
    if request.user.role not in ['warehouse', 'purchasing']:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    branch = get_object_or_404(Branch, branch_id=branch_id)
    
    return JsonResponse({
        'branch_id': branch.branch_id,
        'branch_name': branch.branch_name,
        'location': branch.location,
        'contact_person': branch.contact_person,
        'phone': branch.phone,
        'is_active': branch.is_active,
        'created_at': branch.created_at.isoformat() if branch.created_at else None,
        'updated_at': branch.updated_at.isoformat() if branch.updated_at else None,
    })

@login_required
def toggle_branch_status(request, branch_id):
    """API endpoint to activate/deactivate branch"""
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'Only warehouse staff can modify branch status.'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed.'}, status=405)
    
    branch = get_object_or_404(Branch, branch_id=branch_id)
    
    try:
        data = json.loads(request.body)
        action = data.get('action')
        activate = data.get('activate')
        
        if action == 'toggle':
            branch.is_active = not branch.is_active
        elif action in ['activate', 'deactivate']:
            branch.is_active = (action == 'activate')
        elif activate is not None:
            branch.is_active = activate
        else:
            return JsonResponse({'error': 'Invalid action specified.'}, status=400)
        
        branch.save()
        
        action_text = 'activated' if branch.is_active else 'deactivated'
        return JsonResponse({
            'success': True,
            'message': f'Branch "{branch.branch_name}" has been {action_text} successfully.',
            'is_active': branch.is_active
        })
        
    except Exception as e:
        return JsonResponse({'error': f'An error occurred: {str(e)}'}, status=500)

# REQUISITION MANAGEMENT VIEWS
@login_required
def requisition_list(request):
    user = request.user
    status_filter = request.GET.get('status')
    
    if user.role == 'staff':
        requisitions = Requisition.objects.filter(requested_by=user)
        if status_filter and status_filter != 'all':
            if status_filter == 'approved':
                requisitions = requisitions.filter(is_approved=True)
            elif status_filter == 'rejected':
                requisitions = requisitions.filter(is_rejected=True)
            elif status_filter == 'forwarded':
                requisitions = requisitions.filter(is_forwarded=True)
            elif status_filter == 'pending':
                requisitions = requisitions.filter(status='pending')
        template_title = "My Requisitions"
    elif user.role == 'warehouse':
        requisitions = Requisition.objects.filter(status__in=['pending', 'under_review'])
        if status_filter and status_filter != 'all':
            if status_filter == 'pending':
                requisitions = requisitions.filter(status='pending')
            elif status_filter == 'under_review':
                requisitions = requisitions.filter(status='under_review')
        template_title = "Requisitions for Review"
    elif user.role == 'purchasing':
        requisitions = Requisition.objects.filter(status='forwarded')
        template_title = "Forwarded Requisitions"
    else:
        requisitions = Requisition.objects.none()
        template_title = "Requisitions"
    
    requisitions = requisitions.select_related('branch', 'requested_by').order_by('-created_at')
    
    for requisition in requisitions:
        items = ResolutionTFEM.objects.filter(requisition=requisition)
        requisition.items_count = items.count()
        requisition.total_quantity = sum(item.quantity for item in items)
    
    # Get counts for different statuses
    if user.role == 'staff':
        user_requisitions = Requisition.objects.filter(requested_by=user)
        status_counts = {
            'all': user_requisitions.count(),
            'pending': user_requisitions.filter(status='pending').count(),
            'under_review': user_requisitions.filter(status='under_review').count(),
            'approved': user_requisitions.filter(is_approved=True).count(),
            'rejected': user_requisitions.filter(is_rejected=True).count(),
            'forwarded': user_requisitions.filter(is_forwarded=True).count(),
        }
    elif user.role == 'warehouse':
        warehouse_requisitions = Requisition.objects.filter(status__in=['pending', 'under_review'])
        status_counts = {
            'all': warehouse_requisitions.count(),
            'pending': warehouse_requisitions.filter(status='pending').count(),
            'under_review': warehouse_requisitions.filter(status='under_review').count(),
            'approved': Requisition.objects.filter(is_approved=True).count(),
            'rejected': Requisition.objects.filter(is_rejected=True).count(),
            'forwarded': Requisition.objects.filter(is_forwarded=True).count(),
        }
    else:
        status_counts = {
            'all': Requisition.objects.count(),
            'pending': Requisition.objects.filter(status='pending').count(),
            'under_review': Requisition.objects.filter(status='under_review').count(),
            'approved': Requisition.objects.filter(is_approved=True).count(),
            'rejected': Requisition.objects.filter(is_rejected=True).count(),
            'forwarded': Requisition.objects.filter(is_forwarded=True).count(),
        }
    
    # Pagination
    paginator = Paginator(requisitions, 10)  # Show 10 requisitions per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'inventory/requisition_list.html', {
        'requisitions': page_obj,
        'template_title': template_title,
        'status_counts': status_counts,
        'user_role': user.role,
    })

@login_required
def requisition_modal_review(request, requisition_id):
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'You do not have permission to review requisitions.'}, status=403)
    
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    total_quantity = sum(item.quantity for item in items)
    
    can_fulfill_completely = True
    out_of_stock_items = []
    low_stock_items = []
    
    for item in items:
        product = item.product
        if product.current_stock < item.quantity:
            can_fulfill_completely = False
            
        if product.current_stock == 0:
            out_of_stock_items.append(item)
        elif product.current_stock < item.quantity:
            future_stock = product.current_stock - min(product.current_stock, item.quantity)
            if future_stock < product.min_stock_level:
                low_stock_items.append({
                    'product': product,
                    'future_stock': future_stock,
                    'requested': item.quantity
                })
    
    # Get status counts for warehouse filter
    warehouse_requisitions = Requisition.objects.filter(status__in=['pending', 'under_review'])
    status_counts = {
        'all': warehouse_requisitions.count(),
        'pending': warehouse_requisitions.filter(status='pending').count(),
        'under_review': warehouse_requisitions.filter(status='under_review').count(),
    }
    
    context = {
        'requisition': requisition,
        'items': items,
        'total_quantity': total_quantity,
        'can_fulfill_completely': can_fulfill_completely,
        'out_of_stock_items': out_of_stock_items,
        'low_stock_items': low_stock_items,
        'status_counts': status_counts,
        'user': request.user,
        'request': request,  # Make sure request is available in template
    }
    
    return render(request, 'inventory/requisition_review_content.html', context)

@login_required
def requisition_add(request):
    if request.user.role != 'staff':
        messages.error(request, 'Only staff members can create requisitions.')
        return redirect('requisition_list')
    
    if request.method == 'POST':
        form = RequisitionForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                requisition = form.save(commit=False)
                requisition.requested_by = request.user
                requisition.status = 'pending'
                requisition.save()
                
                products = request.POST.getlist('product')
                quantities = request.POST.getlist('quantity')
                
                for product_id, quantity in zip(products, quantities):
                    if product_id and quantity:
                        product = Product.objects.get(product_id=product_id)
                        ResolutionTFEM.objects.create(
                            requisition=requisition,
                            product=product,
                            quantity=int(quantity)
                        )
                
                messages.success(request, f'Requisition #{requisition.regulation_id} created successfully!')
                return redirect('requisition_list')
    else:
        form = RequisitionForm()
    
    products = Product.objects.all()
    return render(request, 'inventory/requisition_form.html', {
        'form': form, 
        'products': products,
        'title': 'Create New Requisition'
    })

@login_required
def requisition_view(request, requisition_id):
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    
    user = request.user
    if user.role == 'staff' and requisition.requested_by != user:
        messages.error(request, 'You can only view your own requisitions.')
        return redirect('requisition_list')
    
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    total_quantity = sum(item.quantity for item in items)
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'inventory/requisition_view_content.html', {
            'requisition': requisition,
            'items': items,
            'total_quantity': total_quantity
        })
    
    return render(request, 'inventory/requisition_view.html', {
        'requisition': requisition,
        'items': items,
        'total_quantity': total_quantity
    })

@login_required
def requisition_modal_view(request, requisition_id):
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    
    user = request.user
    if user.role == 'staff' and requisition.requested_by != user:
        return JsonResponse({'error': 'You can only view your own requisitions.'}, status=403)
    
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    total_quantity = sum(item.quantity for item in items)
    
    # Calculate stock availability for the summary
    can_fulfill_completely = True
    out_of_stock_items = []
    low_stock_items = []
    
    for item in items:
        product = item.product
        if product.current_stock < item.quantity:
            can_fulfill_completely = False
            
        if product.current_stock == 0:
            out_of_stock_items.append(item)
        elif product.current_stock < item.quantity:
            future_stock = product.current_stock - min(product.current_stock, item.quantity)
            if future_stock < product.min_stock_level:
                low_stock_items.append({
                    'product': product,
                    'future_stock': future_stock,
                    'requested': item.quantity
                })
    
    return render(request, 'inventory/requisition_view_content.html', {
        'requisition': requisition,
        'items': items,
        'total_quantity': total_quantity,
        'can_fulfill_completely': can_fulfill_completely,
        'out_of_stock_items': out_of_stock_items,
        'low_stock_items': low_stock_items
    })

@login_required
def requisition_review(request, requisition_id):
    if request.user.role != 'warehouse':
        messages.error(request, 'You do not have permission to review requisitions.')
        return redirect('requisition_list')
    
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    total_quantity = sum(item.quantity for item in items)
    
    can_fulfill_completely = True
    out_of_stock_items = []
    low_stock_items = []
    
    for item in items:
        product = item.product
        if product.current_stock < item.quantity:
            can_fulfill_completely = False
            
        if product.current_stock == 0:
            out_of_stock_items.append(item)
        elif product.current_stock < item.quantity:
            future_stock = product.current_stock - min(product.current_stock, item.quantity)
            if future_stock < product.min_stock_level:
                low_stock_items.append({
                    'product': product,
                    'future_stock': future_stock,
                    'requested': item.quantity
                })
    
    if request.method == 'POST':
        action = request.POST.get('action')
        review_notes = request.POST.get('review_notes', '')
        
        if action == 'approve':
            return approve_requisition(request, requisition, review_notes)
        elif action == 'reject':
            return reject_requisition(request, requisition, review_notes)
        elif action == 'forward':
            return forward_requisition(request, requisition, review_notes)
        elif action == 'under_review':
            requisition.status = 'under_review'
            requisition.review_notes = review_notes
            requisition.save()
            messages.success(request, 'Requisition marked as under review.')
            return redirect('requisition_list')
    
    context = {
        'requisition': requisition,
        'items': items,
        'total_quantity': total_quantity,
        'can_fulfill_completely': can_fulfill_completely,
        'out_of_stock_items': out_of_stock_items,
        'low_stock_items': low_stock_items,
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'inventory/requisition_review_content.html', context)
    
    return render(request, 'inventory/requisition_review.html', context)

def approve_requisition(request, requisition, review_notes):
    """Approve requisition and deduct stock from inventory"""
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    
    # Check if we can approve (all items have sufficient stock)
    can_approve = True
    for item in items:
        if item.product.current_stock < item.quantity:
            can_approve = False
            break
    
    if not can_approve:
        messages.error(request, 'Cannot approve requisition - insufficient stock available.')
        return redirect('requisition_review', requisition_id=requisition.regulation_id)
    
    try:
        with transaction.atomic():
            # Deduct from main inventory and add to branch inventory
            for item in items:
                product = item.product
                # Deduct from main warehouse inventory
                product.current_stock -= item.quantity
                product.save()
                
                # Add to branch inventory
                try:
                    branch_inventory = Inventory.objects.get(
                        branch=requisition.branch, 
                        product=product
                    )
                    branch_inventory.current_stock += item.quantity
                    branch_inventory.save()
                except Inventory.DoesNotExist:
                    # Create new branch inventory record if it doesn't exist
                    Inventory.objects.create(
                        branch=requisition.branch,
                        product=product,
                        current_stock=item.quantity
                    )
            
            # Update requisition status
            requisition.status = 'approved'
            requisition.reviewed_by = request.user
            requisition.review_notes = review_notes
            requisition.reviewed_at = timezone.now()
            requisition.is_approved = True
            requisition.is_rejected = False
            requisition.is_forwarded = False
            requisition.approved_at = timezone.now()
            requisition.save()
            
            # Create notification for the staff member
            create_notification(
                user=requisition.requested_by,
                notification_type='requisition_approved',
                title='Requisition Approved',
                message=f'Your requisition REQ{requisition.regulation_id:03d} has been approved and fulfilled.',
                related_id=requisition.regulation_id
            )
            
            messages.success(request, 'Requisition approved and inventory updated successfully!')
            
    except Exception as e:
        messages.error(request, f'Error approving requisition: {str(e)}')
    
    return redirect('requisition_list')

def reject_requisition(request, requisition, review_notes):
    """Reject requisition and notify staff member"""
    try:
        with transaction.atomic():
            # Update requisition status
            requisition.status = 'rejected'
            requisition.reviewed_by = request.user
            requisition.review_notes = review_notes
            requisition.reviewed_at = timezone.now()
            requisition.is_approved = False
            requisition.is_rejected = True
            requisition.is_forwarded = False
            requisition.rejected_at = timezone.now()
            requisition.save()
            
            # Create notification for the staff member
            create_notification(
                user=requisition.requested_by,
                notification_type='requisition_rejected',
                title='Requisition Rejected',
                message=f'Your requisition REQ{requisition.regulation_id:03d} has been rejected. Reason: {review_notes}',
                related_id=requisition.regulation_id
            )
            
            messages.success(request, 'Requisition rejected. The staff member has been notified.')
            
    except Exception as e:
        messages.error(request, f'Error rejecting requisition: {str(e)}')
    
    return redirect('requisition_list')

def forward_requisition(request, requisition, review_notes):
    """Forward requisition to purchasing department"""
    try:
        with transaction.atomic():
            # Update requisition status
            requisition.status = 'forwarded'
            requisition.reviewed_by = request.user
            requisition.review_notes = review_notes
            requisition.reviewed_at = timezone.now()
            requisition.is_approved = False
            requisition.is_rejected = False
            requisition.is_forwarded = True
            requisition.forwarded_at = timezone.now()
            requisition.save()
            
            # Create notifications for all purchasing officers
            purchasing_officers = CustomUser.objects.filter(role='purchasing')
            for officer in purchasing_officers:
                create_notification(
                    user=officer,
                    notification_type='requisition_forwarded',
                    title='Requisition Forwarded',
                    message=f'Requisition REQ{requisition.regulation_id:03d} from {requisition.branch.branch_name} has been forwarded for purchasing.',
                    related_id=requisition.regulation_id
                )
            
            messages.success(request, 'Requisition forwarded to purchasing department.')
            
    except Exception as e:
        messages.error(request, f'Error forwarding requisition: {str(e)}')
    
    return redirect('requisition_list')

@login_required
def requisition_modal_review(request, requisition_id):
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'You do not have permission to review requisitions.'}, status=403)
    
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    total_quantity = sum(item.quantity for item in items)
    
    can_fulfill_completely = True
    out_of_stock_items = []
    low_stock_items = []
    
    for item in items:
        product = item.product
        if product.current_stock < item.quantity:
            can_fulfill_completely = False
            
        if product.current_stock == 0:
            out_of_stock_items.append(item)
        elif product.current_stock < item.quantity:
            future_stock = product.current_stock - min(product.current_stock, item.quantity)
            if future_stock < product.min_stock_level:
                low_stock_items.append({
                    'product': product,
                    'future_stock': future_stock,
                    'requested': item.quantity
                })
    
    context = {
        'requisition': requisition,
        'items': items,
        'total_quantity': total_quantity,
        'can_fulfill_completely': can_fulfill_completely,
        'out_of_stock_items': out_of_stock_items,
        'low_stock_items': low_stock_items,
    }
    
    return render(request, 'inventory/requisition_review_content.html', context)

@login_required
def submit_requisition_review(request, requisition_id):
    """AJAX endpoint for submitting requisition review from modal"""
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'You do not have permission to review requisitions.'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed.'}, status=405)
    
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    
    action = request.POST.get('action')
    review_notes = request.POST.get('review_notes', '')
    
    try:
        if action == 'approve':
            # Check if we can approve (all items have sufficient stock)
            can_approve = True
            for item in items:
                if item.product.current_stock < item.quantity:
                    can_approve = False
                    break
            
            if not can_approve:
                return JsonResponse({'error': 'Cannot approve requisition - insufficient stock available.'}, status=400)
            
            with transaction.atomic():
                # Deduct from main inventory and add to branch inventory
                for item in items:
                    product = item.product
                    # Deduct from main warehouse inventory
                    product.current_stock -= item.quantity
                    product.save()
                    
                    # Add to branch inventory
                    try:
                        branch_inventory = Inventory.objects.get(
                            branch=requisition.branch, 
                            product=product
                        )
                        branch_inventory.current_stock += item.quantity
                        branch_inventory.save()
                    except Inventory.DoesNotExist:
                        # Create new branch inventory record if it doesn't exist
                        Inventory.objects.create(
                            branch=requisition.branch,
                            product=product,
                            current_stock=item.quantity
                        )
                
                # Update requisition status
                requisition.status = 'approved'
                requisition.reviewed_by = request.user
                requisition.review_notes = review_notes
                requisition.reviewed_at = timezone.now()
                requisition.is_approved = True
                requisition.is_rejected = False
                requisition.is_forwarded = False
                requisition.approved_at = timezone.now()
                requisition.save()
                
                # Create notification for the staff member
                create_notification(
                    user=requisition.requested_by,
                    notification_type='requisition_approved',
                    title='Requisition Approved',
                    message=f'Your requisition REQ{requisition.regulation_id:03d} has been approved and fulfilled.',
                    related_id=requisition.regulation_id
                )
                
                return JsonResponse({
                    'success': True,
                    'message': 'Requisition approved and inventory updated successfully!',
                    'new_status': 'approved',
                    'new_status_display': 'Approved'
                })
                
        elif action == 'reject':
            with transaction.atomic():
                # Update requisition status
                requisition.status = 'rejected'
                requisition.reviewed_by = request.user
                requisition.review_notes = review_notes
                requisition.reviewed_at = timezone.now()
                requisition.is_approved = False
                requisition.is_rejected = True
                requisition.is_forwarded = False
                requisition.rejected_at = timezone.now()
                requisition.save()
                
                # Create notification for the staff member
                create_notification(
                    user=requisition.requested_by,
                    notification_type='requisition_rejected',
                    title='Requisition Rejected',
                    message=f'Your requisition REQ{requisition.regulation_id:03d} has been rejected. Reason: {review_notes}',
                    related_id=requisition.regulation_id
                )
                
                return JsonResponse({
                    'success': True,
                    'message': 'Requisition rejected. The staff member has been notified.',
                    'new_status': 'rejected',
                    'new_status_display': 'Rejected'
                })
            
        elif action == 'forward':
            with transaction.atomic():
                # Update requisition status
                requisition.status = 'forwarded'
                requisition.reviewed_by = request.user
                requisition.review_notes = review_notes
                requisition.reviewed_at = timezone.now()
                requisition.is_approved = False
                requisition.is_rejected = False
                requisition.is_forwarded = True
                requisition.forwarded_at = timezone.now()
                requisition.save()
                
                # Create notifications for all purchasing officers
                purchasing_officers = CustomUser.objects.filter(role='purchasing')
                for officer in purchasing_officers:
                    create_notification(
                        user=officer,
                        notification_type='requisition_forwarded',
                        title='Requisition Forwarded',
                        message=f'Requisition REQ{requisition.regulation_id:03d} from {requisition.branch.branch_name} has been forwarded for purchasing.',
                        related_id=requisition.regulation_id
                    )
                
                return JsonResponse({
                    'success': True,
                    'message': 'Requisition forwarded to purchasing department.',
                    'new_status': 'forwarded',
                    'new_status_display': 'Forwarded to Purchasing'
                })
        
        else:
            return JsonResponse({'error': 'Invalid action specified.'}, status=400)
            
    except Exception as e:
        return JsonResponse({'error': f'An error occurred: {str(e)}'}, status=500)

# PURCHASE ORDER MANAGEMENT VIEWS
@login_required
def purchase_order_list(request):
    user = request.user
    if user.role in ['purchasing', 'warehouse']:
        purchase_orders = PurchaseOrder.objects.select_related('regulation', 'prepared_by', 'selected_supplier').all().order_by('-created_at')
    else:
        purchase_orders = PurchaseOrder.objects.none()
        messages.error(request, 'You do not have permission to view purchase orders.')
    
    for po in purchase_orders:
        items = POTFEM.objects.filter(purchase_order=po)
        po.total_amount = sum(item.quantity * item.unit_price for item in items)
    
    return render(request, 'inventory/purchase_order_list.html', {
        'purchase_orders': purchase_orders,
        'user_role': user.role
    })

@login_required
def purchase_order_add(request):
    if request.user.role != 'purchasing':
        messages.error(request, 'Only purchasing officers can create purchase orders.')
        return redirect('purchase_order_list')
    
    requisition_id = request.GET.get('requisition')
    initial_requisition = None
    
    if requisition_id:
        initial_requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    
    if request.method == 'POST':
        form = PurchaseOrderForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Create purchase order
                purchase_order = form.save(commit=False)
                purchase_order.prepared_by = request.user
                purchase_order.status = 'quotes_requested'
                
                if initial_requisition:
                    purchase_order.regulation = initial_requisition
                    # Update requisition status
                    initial_requisition.status = 'issued'
                    initial_requisition.save()
                
                purchase_order.save()
                
                # Create supplier quotes for all 3 suppliers
                quotes_data = []
                selected_quote_number = int(request.POST.get('selected_quote', 1))
                
                for i in range(1, 4):
                    supplier_id = request.POST.get(f'supplier_{i}')
                    quote_amount = request.POST.get(f'quote_amount_{i}')
                    quote_notes = request.POST.get(f'quote_notes_{i}', '')
                    
                    if supplier_id and quote_amount:
                        supplier = get_object_or_404(Supplier, supplier_id=supplier_id)
                        is_selected = (i == selected_quote_number)
                        
                        quote = SupplierQuote.objects.create(
                            purchase_order=purchase_order,
                            supplier=supplier,
                            quote_amount=quote_amount,
                            quote_notes=quote_notes,
                            is_selected=is_selected
                        )
                        
                        quotes_data.append({
                            'supplier': supplier,
                            'amount': quote_amount,
                            'is_selected': is_selected
                        })
                        
                        if is_selected:
                            purchase_order.selected_supplier = supplier
                            purchase_order.total_amount = quote_amount
                            purchase_order.status = 'supplier_selected'
                
                purchase_order.save()
                
                # Create notifications for all purchasing officers about the new quotes
                purchasing_officers = CustomUser.objects.filter(role='purchasing')
                for officer in purchasing_officers:
                    create_notification(
                        user=officer,
                        notification_type='quotes_requested',
                        title='New Quotes Requested',
                        message=f'Purchase Order PO{purchase_order.po_id:03d} has received quotes from {len(quotes_data)} suppliers.',
                        related_id=purchase_order.po_id
                    )
                
                # Create notification for the selected supplier if any
                if purchase_order.selected_supplier:
                    create_notification(
                        user=request.user,
                        notification_type='supplier_selected',
                        title='Supplier Selected',
                        message=f'Supplier {purchase_order.selected_supplier.supplier_name} selected for PO{purchase_order.po_id:03d}',
                        related_id=purchase_order.po_id
                    )
                
                messages.success(request, f'Purchase Order #{purchase_order.po_id} created with {len(quotes_data)} supplier quotes!')
                return redirect('purchase_order_list')
    else:
        form = PurchaseOrderForm()
    
    products = Product.objects.all()
    suppliers = Supplier.objects.all()
    return render(request, 'inventory/purchase_order_form.html', {
        'form': form,
        'products': products,
        'suppliers': suppliers,
        'title': 'Create New Purchase Order with Quotes',
        'initial_requisition': initial_requisition
    })

@login_required
def purchase_order_view(request, po_id):
    purchase_order = get_object_or_404(PurchaseOrder, po_id=po_id)
    items = POTFEM.objects.filter(purchase_order=purchase_order).select_related('product')
    
    total_amount = sum(item.quantity * item.unit_price for item in items)
    total_quantity = sum(item.quantity for item in items)
    
    return render(request, 'inventory/purchase_order_view.html', {
        'purchase_order': purchase_order,
        'items': items,
        'total_amount': total_amount,
        'total_quantity': total_quantity
    })

@login_required
def purchase_order_edit(request, po_id):
    if request.user.role != 'purchasing':
        messages.error(request, 'Only purchasing officers can edit purchase orders.')
        return redirect('purchase_order_list')
    
    purchase_order = get_object_or_404(PurchaseOrder, po_id=po_id)
    
    if purchase_order.status != 'draft':
        messages.error(request, 'Only draft purchase orders can be edited.')
        return redirect('purchase_order_list')
    
    if request.method == 'POST':
        form = PurchaseOrderForm(request.POST, instance=purchase_order)
        if form.is_valid():
            with transaction.atomic():
                purchase_order = form.save()
                
                POTFEM.objects.filter(purchase_order=purchase_order).delete()
                
                products = request.POST.getlist('product')
                quantities = request.POST.getlist('quantity')
                unit_prices = request.POST.getlist('unit_price')
                
                for product_id, quantity, unit_price in zip(products, quantities, unit_prices):
                    if product_id and quantity and unit_price:
                        product = Product.objects.get(product_id=product_id)
                        POTFEM.objects.create(
                            purchase_order=purchase_order,
                            product=product,
                            quantity=int(quantity),
                            unit_price=float(unit_price)
                        )
                
                messages.success(request, f'Purchase Order #{purchase_order.po_id} updated successfully!')
                return redirect('purchase_order_list')
    else:
        form = PurchaseOrderForm(instance=purchase_order)
    
    items = POTFEM.objects.filter(purchase_order=purchase_order)
    products = Product.objects.all()
    suppliers = Supplier.objects.all()
    
    return render(request, 'inventory/purchase_order_form.html', {
        'form': form,
        'products': products,
        'suppliers': suppliers,
        'title': 'Edit Purchase Order',
        'items': items,
        'edit_mode': True
    })

@login_required
def purchase_order_update_status(request, po_id):
    if request.user.role != 'purchasing':
        messages.error(request, 'Only purchasing officers can update purchase order status.')
        return redirect('purchase_order_list')
    
    purchase_order = get_object_or_404(PurchaseOrder, po_id=po_id)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(PurchaseOrder.STATUS_CHOICES):
            old_status = purchase_order.status
            purchase_order.status = new_status
            purchase_order.save()
            
            messages.success(request, f'Purchase Order #{purchase_order.po_id} status updated from {old_status} to {new_status}.')
        else:
            messages.error(request, 'Invalid status provided.')
    
    return redirect('purchase_order_list')

@login_required
def get_purchase_order_quotes(request, po_id):
    """API endpoint to get quotes for a purchase order"""
    if request.user.role != 'purchasing':
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    purchase_order = get_object_or_404(PurchaseOrder, po_id=po_id)
    quotes = SupplierQuote.objects.filter(purchase_order=purchase_order).select_related('supplier')
    
    quotes_data = []
    for quote in quotes:
        quotes_data.append({
            'quote_id': quote.quote_id,
            'supplier_id': quote.supplier.supplier_id,
            'supplier_name': quote.supplier.supplier_name,
            'quote_amount': str(quote.quote_amount),
            'quote_notes': quote.quote_notes,
            'is_selected': quote.is_selected,
            'submitted_at': quote.submitted_at.isoformat() if quote.submitted_at else None
        })
    
    return JsonResponse({'quotes': quotes_data})

@login_required
def select_supplier_for_po(request, po_id):
    """API endpoint to select a supplier for a purchase order"""
    if request.user.role != 'purchasing':
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed'}, status=405)
    
    purchase_order = get_object_or_404(PurchaseOrder, po_id=po_id)
    
    try:
        data = json.loads(request.body)
        quote_id = data.get('quote_id')
        
        if not quote_id:
            return JsonResponse({'error': 'Quote ID is required'}, status=400)
        
        with transaction.atomic():
            # Get the selected quote
            selected_quote = get_object_or_404(SupplierQuote, quote_id=quote_id, purchase_order=purchase_order)
            
            # Unselect all other quotes
            SupplierQuote.objects.filter(purchase_order=purchase_order).update(is_selected=False)
            
            # Select this quote
            selected_quote.is_selected = True
            selected_quote.save()
            
            # Update purchase order
            purchase_order.selected_supplier = selected_quote.supplier
            purchase_order.total_amount = selected_quote.quote_amount
            purchase_order.status = 'supplier_selected'
            purchase_order.save()
            
            # Create notification
            create_notification(
                user=request.user,
                notification_type='supplier_selected',
                title='Supplier Selected',
                message=f'Supplier {selected_quote.supplier.supplier_name} selected for PO{purchase_order.po_id:03d}',
                related_id=purchase_order.po_id
            )
            
            return JsonResponse({
                'success': True,
                'message': f'Supplier {selected_quote.supplier.supplier_name} selected successfully',
                'selected_supplier': selected_quote.supplier.supplier_name,
                'total_amount': str(selected_quote.quote_amount)
            })
            
    except Exception as e:
        return JsonResponse({'error': f'An error occurred: {str(e)}'}, status=500)

# INVENTORY MANAGEMENT VIEWS
@login_required
def inventory_list(request):
    if request.user.role not in ['warehouse', 'purchasing']:
        messages.error(request, 'You do not have permission to view inventory.')
        return redirect('home')
    
    products = Product.objects.all()
    
    for product in products:
        if product.current_stock <= product.min_stock_level:
            product.stock_status = 'low'
            product.status_class = 'rejected'
        elif product.current_stock <= product.min_stock_level * 2:
            product.stock_status = 'warning'
            product.status_class = 'pending'
        else:
            product.stock_status = 'good'
            product.status_class = 'approved'
    
    return render(request, 'inventory/inventory_list.html', {'products': products})

@login_required
def inventory_update(request, inventory_id):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can update inventory.')
        return redirect('inventory_list')
    
    inventory = get_object_or_404(Inventory, inventory_id=inventory_id)
    
    if request.method == 'POST':
        form = InventoryForm(request.POST, instance=inventory)
        if form.is_valid():
            form.save()
            
            if inventory.branch.branch_name.lower() == 'main warehouse':
                product = inventory.product
                product.current_stock = inventory.current_stock
                product.save()
            
            messages.success(request, 'Inventory updated successfully!')
            return redirect('inventory_list')
    else:
        form = InventoryForm(instance=inventory)
    
    return render(request, 'inventory/inventory_form.html', {
        'form': form,
        'title': 'Update Inventory'
    })

@login_required
def inventory_add(request):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can add inventory items.')
        return redirect('inventory_list')
    
    if request.method == 'POST':
        form = InventoryForm(request.POST)
        if form.is_valid():
            inventory = form.save()
            
            if inventory.branch.branch_name.lower() == 'main warehouse':
                product = inventory.product
                product.current_stock = inventory.current_stock
                product.save()
            
            messages.success(request, 'Inventory item added successfully!')
            return redirect('inventory_list')
    else:
        form = InventoryForm()
    
    return render(request, 'inventory/inventory_form.html', {
        'form': form,
        'title': 'Add Inventory Item'
    })

# PRODUCT MANAGEMENT VIEWS
@login_required
def product_add(request):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can add products.')
        return redirect('inventory_list')
    
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Product "{product.product_name}" added successfully!')
            return redirect('inventory_list')
    else:
        form = ProductForm()
    
    return render(request, 'inventory/product_form.html', {
        'form': form,
        'title': 'Add New Product'
    })

@login_required
def product_edit(request, product_id):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can edit products.')
        return redirect('inventory_list')
    
    product = get_object_or_404(Product, product_id=product_id)
    
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Product "{product.product_name}" updated successfully!')
            return redirect('inventory_list')
    else:
        form = ProductForm(instance=product)
    
    return render(request, 'inventory/product_form.html', {
        'form': form,
        'title': f'Edit Product - {product.product_name}'
    })

@login_required
def product_delete(request, product_id):
    if request.user.role != 'warehouse':
        messages.error(request, 'Only warehouse staff can delete products.')
        return redirect('inventory_list')
    
    product = get_object_or_404(Product, product_id=product_id)
    
    if request.method == 'POST':
        product_name = product.product_name
        product.delete()
        messages.success(request, f'Product "{product_name}" deleted successfully!')
        return redirect('inventory_list')
    
    return render(request, 'inventory/product_confirm_delete.html', {
        'product': product
    })

@login_required
def product_activate(request, product_id):
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'Only warehouse staff can activate products.'}, status=403)
    
    product = get_object_or_404(Product, product_id=product_id)
    
    return JsonResponse({'success': True, 'message': 'Product activated successfully'})

@login_required
def product_deactivate(request, product_id):
    if request.user.role != 'warehouse':
        return JsonResponse({'error': 'Only warehouse staff can deactivate products.'}, status=403)
    
    product = get_object_or_404(Product, product_id=product_id)
    
    product.current_stock = 0
    product.save()
    
    return JsonResponse({'success': True, 'message': 'Product deactivated successfully'})

# API VIEWS
@login_required
def get_requisition_items(request, requisition_id):
    if request.user.role != 'purchasing':
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    requisition = get_object_or_404(Requisition, regulation_id=requisition_id)
    items = ResolutionTFEM.objects.filter(requisition=requisition).select_related('product')
    
    items_data = []
    for item in items:
        items_data.append({
            'product_id': item.product.product_id,
            'product_name': item.product.product_name,
            'quantity': item.quantity,
            'category': item.product.category
        })
    
    return JsonResponse({'items': items_data})

@login_required
def get_product_details(request, product_id):
    product = get_object_or_404(Product, product_id=product_id)
    
    return JsonResponse({
        'product_id': product.product_id,
        'product_name': product.product_name,
        'category': product.category,
        'current_stock': product.current_stock,
        'min_stock_level': product.min_stock_level
    })