import os
import uuid
import pandas as pd
from flask import Flask, render_template, request, jsonify, send_file, session
from werkzeug.utils import secure_filename
from utils.file_processor import FileProcessor
from utils.column_detector import ColumnDetector
from utils.analyzer import DataAnalyzer
from utils.visualizer import Visualizer

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-here')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max

# Создаем папки если их нет
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/plots', exist_ok=True)

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_files():
    """Загрузка файлов и первичный анализ"""
    print("=== НАЧАЛО ЗАГРУЗКИ ===")
    
    if 'files' not in request.files:
        return jsonify({'error': 'No files uploaded'}), 400
    
    files = request.files.getlist('files')
    print(f"Получено файлов: {len(files)}")
    
    if not files or files[0].filename == '':
        return jsonify({'error': 'No files selected'}), 400
    
    session_id = str(uuid.uuid4())
    uploaded_files = []
    
    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_{filename}")
            file.save(filepath)
            uploaded_files.append(filepath)
            print(f"✓ Файл сохранен: {filename}")
    
    if not uploaded_files:
        return jsonify({'error': 'No valid files uploaded'}), 400
    
    try:
        # Объединяем файлы
        processor = FileProcessor()
        merged_df, merge_info = processor.merge_excel_files(uploaded_files)
        
        # Заменяем NaN на None (для корректного JSON)
        merged_df = merged_df.where(pd.notnull(merged_df), None)
        
        # Сохраняем объединенный файл
        merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
        merged_df.to_excel(merged_path, index=False)
        
        # Анализируем структуру данных
        detector = ColumnDetector()
        columns_analysis = detector.analyze_columns(merged_df)
        
        # Предлагаем варианты анализа
        analyzer = DataAnalyzer(merged_df)
        analysis_options = analyzer.suggest_analysis_options()
        
        # Подготавливаем preview с заменой NaN
        preview_data = merged_df.head(10).to_dict('records')
        # Очищаем preview от NaN
        for row in preview_data:
            for key, value in row.items():
                if pd.isna(value):
                    row[key] = None
        
        # Сохраняем данные в сессии
        session['session_id'] = session_id
        session['merge_info'] = merge_info
        session['columns_analysis'] = columns_analysis
        session['column_names'] = merged_df.columns.tolist()
        session['data_preview'] = preview_data
        
        response_data = {
            'session_id': session_id,
            'merge_info': merge_info,
            'columns_analysis': columns_analysis,
            'analysis_options': analysis_options,
            'column_names': merged_df.columns.tolist(),
            'preview': preview_data
        }
        
        print("✓ Данные успешно подготовлены")
        return jsonify(response_data)
        
    except Exception as e:
        print(f"✗ Ошибка обработки: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Processing error: {str(e)}'}), 500

@app.route('/analyze', methods=['POST'])
def analyze():
    """Выполнение анализа на основе выбранных параметров"""
    data = request.json
    analysis_type = data.get('analysis_type')
    custom_config = data.get('custom_config', {})
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    # Загружаем объединенный файл
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    if not os.path.exists(merged_path):
        return jsonify({'error': 'Merged file not found'}), 400
    
    df = pd.read_excel(merged_path)
    analyzer = DataAnalyzer(df)
    
    # Выполняем анализ
    if analysis_type == 'custom':
        result = analyzer.custom_analysis(custom_config)
    else:
        result = analyzer.predefined_analysis(analysis_type)
    
    # Создаем визуализацию
    visualizer = Visualizer()
    plot_path = visualizer.create_plot(result['data'], result.get('plot_type', 'bar'))
    
    return jsonify({
        'result': result,
        'plot_path': plot_path,
        'summary': result.get('summary', {})
    })

@app.route('/download/<file_type>')
def download(file_type):
    """Скачивание результата"""
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    if file_type == 'merged':
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
        return send_file(filepath, as_attachment=True, download_name='merged_data.xlsx')
    
    elif file_type == 'analysis':
        return jsonify({'error': 'Analysis result not found'}), 404
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/manual-columns', methods=['POST'])
def manual_columns():
    """Ручная настройка колонок пользователем"""
    data = request.json
    column_mapping = data.get('column_mapping', {})
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    # Загружаем данные
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    df = pd.read_excel(merged_path)
    
    # Переименовываем колонки согласно маппингу пользователя
    df_renamed = df.rename(columns=column_mapping)
    
    # Сохраняем обновленный файл
    df_renamed.to_excel(merged_path, index=False)
    
    # Обновляем анализ
    detector = ColumnDetector()
    columns_analysis = detector.analyze_columns(df_renamed)
    
    session['columns_analysis'] = columns_analysis
    session['column_names'] = df_renamed.columns.tolist()
    
    return jsonify({
        'success': True,
        'columns_analysis': columns_analysis,
        'column_names': df_renamed.columns.tolist()
    })

@app.route('/debug', methods=['GET'])
def debug():
    """Диагностический маршрут"""
    import sys
    return jsonify({
        'upload_folder_exists': os.path.exists('uploads'),
        'upload_folder_writable': os.access('uploads', os.W_OK) if os.path.exists('uploads') else False,
        'static_plots_exists': os.path.exists('static/plots'),
        'python_version': sys.version,
        'current_directory': os.getcwd(),
        'files_in_upload': os.listdir('uploads') if os.path.exists('uploads') else []
    })

@app.route('/test')
def test_page():
    """Тестовая страница для загрузки файлов"""
    return render_template('test.html')

@app.route('/get-unique-values', methods=['POST'])
def get_unique_values():
    """Получение уникальных значений из колонки"""
    data = request.json
    column = data.get('column')
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    df = pd.read_excel(merged_path)
    
    unique_values = df[column].dropna().unique().tolist()
    return jsonify({'values': unique_values[:100]})  # Ограничиваем 100 значениями

@app.route('/custom-analysis', methods=['POST'])
def custom_analysis():
    """Пользовательский анализ с гибкими настройками"""
    data = request.json
    analysis_type = data.get('analysis_type')
    config = data.get('config', {})
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    df = pd.read_excel(merged_path)
    
    result = {}
    
    if analysis_type == 'group_by':
        group_by = config.get('group_by')
        metrics = config.get('metrics', [])
        
        if group_by and metrics:
            grouped = df.groupby(group_by)[metrics].agg(['sum', 'mean', 'count'])
            grouped = grouped.fillna(0)
            result = {
                'type': 'group_by',
                'data': grouped.reset_index().to_dict('records'),
                'columns': [group_by] + [f"{m}_{agg}" for m in metrics for agg in ['sum', 'mean', 'count']],
                'summary': {'total_groups': len(grouped)}
            }
    
    elif analysis_type == 'filter':
        filter_column = config.get('filter_column')
        filter_values = config.get('filter_values', [])
        
        if filter_column and filter_values:
            filtered_df = df[df[filter_column].isin(filter_values)]
            result = {
                'type': 'filter',
                'data': filtered_df.to_dict('records'),
                'columns': filtered_df.columns.tolist(),
                'summary': {'filtered_rows': len(filtered_df), 'total_rows': len(df)}
            }
    
    elif analysis_type == 'price_analysis':
        product_column = config.get('product_column')
        product = config.get('product')
        price_column = config.get('price_column')
        
        if product_column and product and price_column:
            product_data = df[df[product_column] == product]
            if not product_data.empty:
                price_stats = {
                    'min': float(product_data[price_column].min()),
                    'max': float(product_data[price_column].max()),
                    'mean': float(product_data[price_column].mean()),
                    'median': float(product_data[price_column].median())
                }
                result = {
                    'type': 'price_analysis',
                    'data': [{'Показатель': k, 'Значение': v} for k, v in price_stats.items()],
                    'columns': ['Показатель', 'Значение'],
                    'summary': price_stats
                }
    
    elif analysis_type == 'returns_analysis':
        returns_column = config.get('returns_column')
        product_column = config.get('product_column')
        
        if returns_column and product_column:
            returns_by_product = df.groupby(product_column)[returns_column].sum().sort_values(ascending=False).head(20)
            result = {
                'type': 'returns_analysis',
                'data': returns_by_product.reset_index().to_dict('records'),
                'columns': [product_column, returns_column],
                'summary': {'top_returns': returns_by_product.index[0] if len(returns_by_product) > 0 else None}
            }
    
    # Создаем визуализацию
    visualizer = Visualizer()
    plot_path = visualizer.create_plot(result.get('data', []), 'bar')
    
    return jsonify({
        'result': result,
        'plot_path': plot_path,
        'summary': result.get('summary', {})
    })

# Маршруты для дашборда

@app.route('/dashboard')
def dashboard():
    """Дашборд аналитики"""
    return render_template('dashboard.html')

@app.route('/dashboard-data')
def dashboard_data():
    """API для получения данных дашборда"""
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    if not os.path.exists(merged_path):
        return jsonify({'error': 'No data loaded'}), 400
    
    df = pd.read_excel(merged_path)
    
    # Определяем колонки
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    
    # Ищем ключевые колонки для KPI
    revenue_col = None
    quantity_col = None
    product_col = None
    category_col = None
    
    for col in df.columns:
        col_lower = col.lower()
        if 'сумма' in col_lower or 'выручк' in col_lower or 'revenue' in col_lower or 'price' in col_lower:
            revenue_col = col
        if 'количество' in col_lower or 'quantity' in col_lower or 'кол-во' in col_lower:
            quantity_col = col
        if 'название' in col_lower or 'товар' in col_lower or 'product' in col_lower or 'name' in col_lower:
            product_col = col
        if 'категория' in col_lower or 'category' in col_lower:
            category_col = col
    
    # KPI расчеты
    total_revenue = df[revenue_col].sum() if revenue_col and revenue_col in df else 0
    total_sales = df[quantity_col].sum() if quantity_col and quantity_col in df else len(df)
    avg_check = total_revenue / total_sales if total_sales > 0 else 0
    total_products = df[product_col].nunique() if product_col and product_col in df else len(df)
    
    # Топ товаров
    top_products = []
    if revenue_col and product_col:
        top_by_revenue = df.groupby(product_col)[revenue_col].sum().sort_values(ascending=False).head(10)
        for product, revenue in top_by_revenue.items():
            quantity = df[df[product_col] == product][quantity_col].sum() if quantity_col else 0
            top_products.append({
                'name': str(product)[:50],
                'revenue': float(revenue),
                'quantity': int(quantity)
            })
    
    # Категории
    categories = {'labels': [], 'values': []}
    if revenue_col and category_col:
        cat_data = df.groupby(category_col)[revenue_col].sum().sort_values(ascending=False).head(6)
        categories['labels'] = [str(c)[:30] for c in cat_data.index]
        categories['values'] = [float(v) for v in cat_data.values]
    
    # Временной тренд
    sales_trend = {'labels': [], 'values': []}
    date_cols = df.select_dtypes(include=['datetime64']).columns.tolist()
    if date_cols and revenue_col:
        df['date'] = pd.to_datetime(df[date_cols[0]])
        trend = df.groupby(df['date'].dt.date)[revenue_col].sum()
        sales_trend['labels'] = [str(d) for d in trend.index[-30:]]
        sales_trend['values'] = [float(v) for v in trend.values[-30:]]
    
    # Проблемные товары (низкий остаток)
    low_stock_products = []
    stock_col = None
    for col in df.columns:
        if 'остат' in col.lower() or 'stock' in col.lower() or 'quantity' in col.lower():
            stock_col = col
            break
    
    if stock_col and product_col:
        low_stock = df.nsmallest(10, stock_col)[[product_col, stock_col]].head(10)
        for _, row in low_stock.iterrows():
            low_stock_products.append({
                'name': str(row[product_col])[:50],
                'stock': float(row[stock_col])
            })
    
    return jsonify({
        'kpi': {
            'total_revenue': float(total_revenue),
            'total_sales': int(total_sales),
            'avg_check': float(avg_check),
            'total_products': int(total_products)
        },
        'top_products': top_products,
        'category_distribution': categories,
        'sales_trend': sales_trend,
        'low_stock_products': low_stock_products,
        'categories': categories['labels']
    })

@app.route('/parametric-report', methods=['POST'])
def parametric_report():
    """Параметрический отчет с настраиваемыми фильтрами"""
    data = request.json
    date_from = data.get('date_from')
    date_to = data.get('date_to')
    category = data.get('category')
    metric = data.get('metric', 'revenue')
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    if not os.path.exists(merged_path):
        return jsonify({'error': 'No data loaded'}), 400
    
    df = pd.read_excel(merged_path)
    
    # Определяем колонки для фильтрации
    revenue_col = None
    quantity_col = None
    category_col = None
    date_col = None
    
    for col in df.columns:
        col_lower = col.lower()
        if 'сумма' in col_lower or 'выручк' in col_lower or 'revenue' in col_lower:
            revenue_col = col
        if 'количество' in col_lower or 'quantity' in col_lower:
            quantity_col = col
        if 'категория' in col_lower or 'category' in col_lower:
            category_col = col
        if 'дата' in col_lower or 'date' in col_lower:
            date_col = col
    
    # Применяем фильтры
    if date_col and (date_from or date_to):
        df[date_col] = pd.to_datetime(df[date_col])
        if date_from:
            df = df[df[date_col] >= pd.to_datetime(date_from)]
        if date_to:
            df = df[df[date_col] <= pd.to_datetime(date_to)]
    
    if category and category_col:
        df = df[df[category_col] == category]
    
    # Выбираем метрику для отчета
    metric_col = revenue_col if metric == 'revenue' else quantity_col if metric == 'quantity' else revenue_col
    metric_label = {
        'revenue': 'Выручка',
        'quantity': 'Количество продаж',
        'profit': 'Прибыль',
        'returns': 'Возвраты'
    }.get(metric, 'Значение')
    
    # Группируем по датам
    report_data = []
    if date_col and metric_col:
        df['period'] = pd.to_datetime(df[date_col]).dt.strftime('%Y-%m-%d')
        grouped = df.groupby('period')[metric_col].sum().sort_index()
        
        for period, value in grouped.items():
            report_data.append({
                'period': period,
                'value': float(value)
            })
    
    return jsonify({
        'data': report_data,
        'labels': [d['period'] for d in report_data],
        'values': [d['value'] for d in report_data],
        'metric_label': metric_label
    })

@app.route('/analyze-enhanced', methods=['POST'])
def analyze_enhanced():
    """Улучшенный анализ с расширенными возможностями"""
    data = request.json
    analysis_type = data.get('analysis_type')
    
    session_id = session.get('session_id')
    if not session_id:
        return jsonify({'error': 'Session expired'}), 400
    
    merged_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_id}_merged.xlsx")
    if not os.path.exists(merged_path):
        return jsonify({'error': 'Merged file not found'}), 400
    
    df = pd.read_excel(merged_path)
    analyzer = DataAnalyzer(df)
    
    # Расширенные типы анализа
    if analysis_type == 'top_products':
        result = analyze_top_products(df)
    elif analysis_type == 'low_stock':
        result = analyze_low_stock(df)
    elif analysis_type == 'returns_analysis':
        result = analyze_returns(df)
    else:
        result = analyzer.predefined_analysis(analysis_type)
    
    # Создаем визуализацию
    visualizer = Visualizer()
    plot_path = visualizer.create_plot(result.get('data', []), result.get('plot_type', 'bar'))
    
    return jsonify({
        'result': result,
        'plot_path': plot_path,
        'summary': result.get('summary', {})
    })

def analyze_top_products(df):
    """Анализ топ-товаров"""
    # Поиск колонок
    revenue_col = None
    quantity_col = None
    product_col = None
    
    for col in df.columns:
        col_lower = col.lower()
        if 'сумма' in col_lower or 'выручк' in col_lower or 'revenue' in col_lower:
            revenue_col = col
        if 'количество' in col_lower or 'quantity' in col_lower:
            quantity_col = col
        if 'название' in col_lower or 'товар' in col_lower or 'product' in col_lower or 'name' in col_lower:
            product_col = col
    
    if not product_col:
        product_col = df.select_dtypes(include=['object']).columns[0] if len(df.select_dtypes(include=['object']).columns) > 0 else df.columns[0]
    
    if revenue_col:
        top = df.groupby(product_col)[revenue_col].sum().sort_values(ascending=False).head(20)
        result_data = [{'Товар': str(p), 'Выручка': float(v)} for p, v in top.items()]
        return {
            'type': 'top_products',
            'data': result_data,
            'columns': ['Товар', 'Выручка'],
            'plot_type': 'bar',
            'summary': {'top_product': result_data[0]['Товар'] if result_data else None}
        }
    else:
        return {'type': 'error', 'data': [], 'summary': {'error': 'Не найдены колонки с данными о продажах'}}

def analyze_low_stock(df):
    """Анализ товаров с низким остатком"""
    stock_col = None
    product_col = None
    
    for col in df.columns:
        col_lower = col.lower()
        if 'остат' in col_lower or 'stock' in col_lower:
            stock_col = col
        if 'название' in col_lower or 'товар' in col_lower or 'product' in col_lower:
            product_col = col
    
    if not product_col:
        product_col = df.select_dtypes(include=['object']).columns[0] if len(df.select_dtypes(include=['object']).columns) > 0 else df.columns[0]
    
    if stock_col:
        low_stock = df.nsmallest(20, stock_col)[[product_col, stock_col]]
        result_data = [{'Товар': str(row[product_col]), 'Остаток': float(row[stock_col])} for _, row in low_stock.iterrows()]
        return {
            'type': 'low_stock',
            'data': result_data,
            'columns': ['Товар', 'Остаток'],
            'plot_type': 'bar',
            'summary': {'critical_count': len([r for r in result_data if r['Остаток'] < 10])}
        }
    else:
        return {'type': 'error', 'data': [], 'summary': {'error': 'Не найдены колонки с остатками'}}

def analyze_returns(df):
    """Анализ возвратов"""
    returns_col = None
    product_col = None
    
    for col in df.columns:
        col_lower = col.lower()
        if 'возврат' in col_lower or 'return' in col_lower:
            returns_col = col
        if 'название' in col_lower or 'товар' in col_lower or 'product' in col_lower:
            product_col = col
    
    if not product_col:
        product_col = df.select_dtypes(include=['object']).columns[0] if len(df.select_dtypes(include=['object']).columns) > 0 else df.columns[0]
    
    if returns_col:
        returns_by_product = df.groupby(product_col)[returns_col].sum().sort_values(ascending=False).head(20)
        result_data = [{'Товар': str(p), 'Возвраты': float(v)} for p, v in returns_by_product.items()]
        return {
            'type': 'returns_analysis',
            'data': result_data,
            'columns': ['Товар', 'Возвраты'],
            'plot_type': 'bar',
            'summary': {'total_returns': sum([r['Возвраты'] for r in result_data])}
        }
    else:
        return {'type': 'error', 'data': [], 'summary': {'error': 'Не найдены колонки с возвратами'}}

@app.route('/test-upload', methods=['POST'])
def test_upload():
    """Простой тестовый маршрут для диагностики"""
    try:
        files = request.files.getlist('files')
        result = {
            'file_count': len(files),
            'file_names': [f.filename for f in files],
            'status': 'ok'
        }
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))