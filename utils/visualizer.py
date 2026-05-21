import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import os
import uuid

class Visualizer:
    def __init__(self):
        self.plot_dir = 'static/plots'
        os.makedirs(self.plot_dir, exist_ok=True)
    
    def create_plot(self, data, plot_type='bar'):
        """Создание интерактивного графика"""
        if not data:
            return None
        
        # Преобразуем данные в DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        else:
            df = df.fillna(0)
        
        if df.empty:
            return None
        
        # Определяем тип графика
        if plot_type == 'bar':
            fig = self._create_bar_chart(df)
        elif plot_type == 'line':
            fig = self._create_line_chart(df)
        elif plot_type == 'heatmap':
            fig = self._create_heatmap(df)
        else:
            fig = self._create_table_view(df)
        
        # Сохраняем как HTML
        plot_id = str(uuid.uuid4())[:8]
        plot_path = os.path.join(self.plot_dir, f'plot_{plot_id}.html')
        fig.write_html(plot_path)
        
        return f'/static/plots/plot_{plot_id}.html'
    
    def _create_bar_chart(self, df):
        """Создание столбчатой диаграммы"""
        # Берем первые две колонки для простоты
        if len(df.columns) >= 2:
            x_col = df.columns[0]
            y_col = df.columns[1]
            
            fig = px.bar(df, x=x_col, y=y_col, 
                        title=f'Анализ по {x_col}',
                        color_discrete_sequence=['#2196F3'])
        else:
            fig = px.bar(df, title='Визуализация данных')
        
        fig.update_layout(
            template='plotly_white',
            height=500,
            margin=dict(l=50, r=50, t=80, b=50)
        )
        
        return fig
    
    def _create_line_chart(self, df):
        """Создание линейного графика"""
        if len(df.columns) >= 2:
            fig = px.line(df, x=df.columns[0], y=df.columns[1],
                         title='Динамика изменений',
                         markers=True)
        else:
            fig = px.line(df, title='Линейный тренд')
        
        fig.update_layout(
            template='plotly_white',
            height=500,
            margin=dict(l=50, r=50, t=80, b=50)
        )
        
        return fig
    
    def _create_heatmap(self, df):
        """Создание тепловой карты корреляции"""
        # Убираем текстовые колонки
        numeric_df = df.select_dtypes(include=['number'])
        
        if not numeric_df.empty:
            corr_matrix = numeric_df.corr()
            fig = px.imshow(corr_matrix,
                           text_auto=True,
                           title='Корреляционная матрица',
                           color_continuous_scale='RdBu')
        else:
            fig = go.Figure()
            fig.add_annotation(text="Нет числовых данных для корреляции",
                             xref="paper", yref="paper",
                             x=0.5, y=0.5, showarrow=False)
        
        fig.update_layout(height=500)
        return fig
    
    def _create_table_view(self, df):
        """Создание табличного представления"""
        fig = go.Figure(data=[go.Table(
            header=dict(values=list(df.columns),
                       fill_color='#2196F3',
                       align='left',
                       font=dict(color='white', size=12)),
            cells=dict(values=[df[col] for col in df.columns],
                      fill_color='#F5F5F5',
                      align='left',
                      font=dict(size=11)))
        ])
        
        fig.update_layout(height=500, margin=dict(l=0, r=0, t=0, b=0))
        return fig