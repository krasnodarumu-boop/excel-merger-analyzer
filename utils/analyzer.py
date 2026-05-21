import pandas as pd
import numpy as np

class DataAnalyzer:
    def __init__(self, df):
        self.df = df
        
    def suggest_analysis_options(self):
        """Предложение вариантов анализа на основе структуры данных"""
        options = []
        
        # Автоопределение возможных сводных таблиц
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        # Фильтруем колонки, где есть хоть какие-то данные
        numeric_cols = [col for col in numeric_cols if self.df[col].notna().any()]
        
        categorical_cols = self.df.select_dtypes(include=['object']).columns.tolist()
        
        if len(numeric_cols) >= 1 and len(categorical_cols) >= 1:
            options.append({
                'id': 'group_summary',
                'name': 'Сводка по категориям',
                'description': f'Группировка по {categorical_cols[0]} и анализ числовых показателей',
                'auto_config': {
                    'group_by': categorical_cols[0],
                    'metrics': numeric_cols[:3]
                }
            })
        
        if len(numeric_cols) >= 2:
            options.append({
                'id': 'correlation',
                'name': 'Анализ взаимосвязей',
                'description': 'Корреляционный анализ числовых показателей',
                'auto_config': {
                    'x_column': numeric_cols[0],
                    'y_column': numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0]
                }
            })
        
        # Проверка наличия временных колонок
        date_cols = self.df.select_dtypes(include=['datetime64']).columns.tolist()
        if date_cols and numeric_cols:
            options.append({
                'id': 'time_trend',
                'name': 'Временной тренд',
                'description': f'Динамика {numeric_cols[0]} по {date_cols[0]}',
                'auto_config': {
                    'date_column': date_cols[0],
                    'metric': numeric_cols[0]
                }
            })
        
        return options
    
    def predefined_analysis(self, analysis_type):
        """Выполнение предопределенного типа анализа"""
        if analysis_type == 'group_summary':
            return self._group_summary_analysis()
        elif analysis_type == 'correlation':
            return self._correlation_analysis()
        elif analysis_type == 'time_trend':
            return self._time_trend_analysis()
        else:
            return self._basic_summary()
    
    def custom_analysis(self, config):
        """Пользовательский анализ с ручной настройкой"""
        group_by = config.get('group_by')
        metrics = config.get('metrics', [])
        
        if group_by and metrics:
            # Группировка по выбранным колонкам
            grouped = self.df.groupby(group_by)[metrics].agg(['sum', 'mean', 'count'])
            
            # Сортируем по сумме
            if 'sum' in grouped.columns.get_level_values(1):
                sorted_data = grouped.sort_values((metrics[0], 'sum'), ascending=False)
            else:
                sorted_data = grouped
            
            result_data = sorted_data.head(20).reset_index()
            
            return {
                'type': 'custom_grouping',
                'data': result_data.to_dict('records'),
                'columns': result_data.columns.tolist(),
                'summary': {
                    'total_groups': len(grouped),
                    'top_value': result_data.iloc[0][group_by] if len(result_data) > 0 else None,
                    'plot_type': 'bar'
                }
            }
        
        return self._basic_summary()
    
    def _group_summary_analysis(self):
        """Сводный анализ по категориям"""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = self.df.select_dtypes(include=['object']).columns.tolist()
        
        if not categorical_cols or not numeric_cols:
            return self._basic_summary()
        
        group_col = categorical_cols[0]
        metric_col = numeric_cols[0]
        
        summary = self.df.groupby(group_col)[metric_col].agg(['sum', 'mean', 'count'])
        summary = summary.sort_values('sum', ascending=False).head(10)
        
        # Заменяем NaN на 0 для чистоты
        summary = summary.fillna(0)
        
        return {
            'type': 'group_summary',
            'data': summary.reset_index().to_dict('records'),
            'columns': ['Категория', 'Сумма', 'Среднее', 'Количество'],
            'plot_type': 'bar',
            'summary': {
                'total_categories': len(summary),
                'max_category': summary.index[0] if len(summary) > 0 else None,
                'max_value': float(summary.iloc[0]['sum']) if len(summary) > 0 else 0
            }
        }
    
    def _correlation_analysis(self):
        """Анализ корреляций"""
        numeric_data = self.df.select_dtypes(include=[np.number])
        
        if len(numeric_data.columns) < 2:
            return self._basic_summary()
        
        correlations = numeric_data.corr()
        # Заменяем NaN на 0
        correlations = correlations.fillna(0)
        
        return {
            'type': 'correlation',
            'data': correlations.reset_index().to_dict('records'),
            'columns': correlations.columns.tolist(),
            'plot_type': 'heatmap',
            'summary': {
                'strongest_corr': correlations.unstack().sort_values(ascending=False).iloc[1] if len(correlations) > 1 else 0,
                'num_variables': len(correlations.columns)
            }
        }
    
    def _time_trend_analysis(self):
        """Анализ временного тренда"""
        date_cols = self.df.select_dtypes(include=['datetime64']).columns
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        
        if not len(date_cols) or not len(numeric_cols):
            return self._basic_summary()
        
        date_col = date_cols[0]
        metric_col = numeric_cols[0]
        
        # Группируем по датам
        trend = self.df.groupby(pd.Grouper(key=date_col, freq='D'))[metric_col].sum()
        trend = trend.fillna(0)
        
        return {
            'type': 'time_trend',
            'data': trend.reset_index().to_dict('records'),
            'columns': ['Дата', 'Значение'],
            'plot_type': 'line',
            'summary': {
                'total_period': f"{trend.index.min() if len(trend) > 0 else 'N/A'} - {trend.index.max() if len(trend) > 0 else 'N/A'}",
                'avg_value': float(trend.mean()) if len(trend) > 0 else 0,
                'trend_direction': 'up' if len(trend) > 1 and trend.iloc[-1] > trend.iloc[0] else 'down'
            }
        }
    
    def _basic_summary(self):
        """Базовая статистика по данным"""
        # Заменяем NaN на 0 для описательной статистики
        df_clean = self.df.fillna(0)
        desc = df_clean.describe()
        
        return {
            'type': 'basic_summary',
            'data': desc.reset_index().to_dict('records'),
            'columns': desc.columns.tolist(),
            'plot_type': 'table',
            'summary': {
                'total_rows': len(self.df),
                'total_columns': len(self.df.columns)
            }
        }