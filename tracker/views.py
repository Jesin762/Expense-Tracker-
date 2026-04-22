import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum
from datetime import datetime, timedelta

from .models import Transaction, Category
from .forms import TransactionForm, UserRegisterForm

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    return render(request, 'auth/login.html', {'form': form})

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            login(request, user)
            messages.success(request, 'Registration successful. Welcome!')
            return redirect('dashboard')
    else:
        form = UserRegisterForm()
    return render(request, 'auth/register.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')

@login_required
def dashboard_view(request):
    transactions = Transaction.objects.filter(user=request.user)
    
    # Calculate totals
    total_income = transactions.filter(type='INCOME').aggregate(Sum('amount'))['amount__sum'] or 0
    total_expense = transactions.filter(type='EXPENSE').aggregate(Sum('amount'))['amount__sum'] or 0
    net_balance = total_income - total_expense

    recent_transactions = transactions.order_by('-date', '-id')[:5]

    # Chart data: Income vs Expense for last 12 months (or simply total grouping by category)
    # Let's do Monthly bar chart for current year
    current_year = datetime.now().year
    monthly_data = transactions.filter(date__year=current_year)
    
    monthly_income = [0]*12
    monthly_expense = [0]*12
    
    for tx in monthly_data:
        month_idx = tx.date.month - 1
        amount = float(tx.amount)
        if tx.type == 'INCOME':
            monthly_income[month_idx] += amount
        else:
            monthly_expense[month_idx] += amount

    # Catgory Donut Chart
    expenses = transactions.filter(type='EXPENSE')
    category_data = expenses.values('category__name', 'category__color').annotate(total=Sum('amount'))
    cat_names = [item['category__name'] for item in category_data if item['category__name']]
    cat_colors = [item['category__color'] for item in category_data if item['category__color']]
    cat_totals = [float(item['total']) for item in category_data if item['total']]

    context = {
        'total_income': total_income,
        'total_expense': total_expense,
        'net_balance': net_balance,
        'recent_transactions': recent_transactions,
        'chart_data': json.dumps({
            'monthly_income': monthly_income,
            'monthly_expense': monthly_expense,
            'cat_names': cat_names,
            'cat_colors': cat_colors,
            'cat_totals': cat_totals,
        })
    }
    return render(request, 'tracker/dashboard.html', context)

@login_required
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user)
    categories = Category.objects.all()

    # Filtering
    search_query = request.GET.get('search', '')
    type_filter = request.GET.get('type', '')
    cat_filter = request.GET.get('category', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if search_query:
        transactions = transactions.filter(title__icontains=search_query)
    if type_filter:
        transactions = transactions.filter(type=type_filter)
    if cat_filter:
        transactions = transactions.filter(category_id=cat_filter)
    if date_from:
        transactions = transactions.filter(date__gte=date_from)
    if date_to:
        transactions = transactions.filter(date__lte=date_to)

    context = {
        'transactions': transactions,
        'categories': categories,
    }
    return render(request, 'tracker/transaction_list.html', context)

@login_required
def transaction_create(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            tx = form.save(commit=False)
            tx.user = request.user
            tx.save()
            messages.success(request, 'Transaction added successfully!')
            return redirect('transaction_list')
    else:
        form = TransactionForm()
    return render(request, 'tracker/transaction_form.html', {'form': form, 'action': 'Add'})

@login_required
def transaction_update(request, pk):
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=tx)
        if form.is_valid():
            form.save()
            messages.success(request, 'Transaction updated!')
            return redirect('transaction_list')
    else:
        form = TransactionForm(instance=tx)
    return render(request, 'tracker/transaction_form.html', {'form': form, 'action': 'Edit'})

@login_required
def transaction_delete(request, pk):
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        tx.delete()
        messages.success(request, 'Transaction deleted!')
        return redirect('transaction_list')
    return render(request, 'tracker/transaction_confirm_delete.html', {'transaction': tx})

@login_required
def reports_view(request):
    transactions = Transaction.objects.filter(user=request.user)
    
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    monthly_txs = transactions.filter(date__year=current_year, date__month=current_month)
    
    income = monthly_txs.filter(type='INCOME').aggregate(Sum('amount'))['amount__sum'] or 0
    expense = monthly_txs.filter(type='EXPENSE').aggregate(Sum('amount'))['amount__sum'] or 0
    
    highest_expense = monthly_txs.filter(type='EXPENSE').order_by('-amount').first()
    
    category_breakdown = monthly_txs.filter(type='EXPENSE').values('category__name', 'category__color').annotate(total=Sum('amount')).order_by('-total')

    context = {
        'current_month_name': datetime.now().strftime('%B %Y'),
        'income': income,
        'expense': expense,
        'net': income - expense,
        'highest_expense': highest_expense,
        'category_breakdown': category_breakdown,
    }
    return render(request, 'tracker/reports.html', context)
