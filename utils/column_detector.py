import pandas as pd
import re

class ColumnDetector:
    def __init__(self):
        self.column_patterns = {
            'id': ['id', 'код', 'артикул', 'article', 'sku', 'номер', 'number'],
            'name': ['название', 'name', 'товар', 'product', 'наименование', 'title'],
            'quantity': ['количество', 'quantity', 'кол-во', 'qty', 'count'],
            'price': ['цена', 'price', 'стоимость', 'cost', 'сумма', 'amount'],
            'date': ['дата', 'date', 'день', 'day', 'период', 'period', 'время', 'time'],
            'category': ['категория', 'category', 'тип', 'type', 'раздел', 'section']
        }
        
    def analyze_columns(self, df):
        """Анализ колонок DataFrame с определением их типа"""
        analysis = {
            'id_columns': [],
            'numeric_columns': [],
            'date_columns': [],
            'text_columns': [],
            'suggested_mapping': {}
        }
        
        for col in df.columns:
            col_lower = col.lower()
            
            # Определяем тип колонки по содержанию
            if df[col].dtype in ['int64', 'float64']:
                analysis['numeric_columns'].append(col)
            elif pd.api.types.is_datetime64_any_dtype(df[col]):
                analysis['date_columns'].append(col)
            else:
                # Проверяем, может это ID (уникальные значения)
                if df[col].nunique() > len(df) * 0.8 and len(df) > 10:
                    analysis['id_columns'].append(col)
                else:
                    analysis['text_columns'].append(col)
            
            # Предлагаем маппинг на основе паттернов
            for col_type, patterns in self.column_patterns.items():
                for pattern in patterns:
                    if pattern in col_lower:
                        analysis['suggested_mapping'][col] = col_type
                        break
        
        # Генерируем предложения по анализу
        analysis['recommendations'] = self._generate_recommendations(analysis)
        
        return analysis
    
    def _generate_recommendations(self, analysis):
        """Генерация рекомендаций на основе обнаруженных колонок"""
        recommendations = []
        
        if len(analysis['numeric_columns']) >= 2:
            recommendations.append({
                'type': 'correlation',
                'title': 'Корреляция между числовыми показателями',
                'description': 'Анализ взаимосвязей между числовыми колонками'
            })
        
        if analysis['date_columns'] and analysis['numeric_columns']:
            recommendations.append({
                'type': 'time_series',
                'title': 'Динамика по времени',
                'description': f'Анализ изменений по датам (колонка {analysis["date_columns"][0]})'
            })
        
        if analysis['id_columns'] and analysis['numeric_columns']:
            recommendations.append({
                'type': 'top_items',
                'title': 'Топ по показателям',
                'description': f'Выявление лидеров по числовым показателям'
            })
        
        if len(analysis['text_columns']) > 0 and analysis['numeric_columns']:
            recommendations.append({
                'type': 'group_by',
                'title': 'Группировка по категориям',
                'description': f'Анализ по текстовым категориям'
            })
        
        return recommendations