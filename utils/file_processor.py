import pandas as pd
import os

class FileProcessor:
    def merge_excel_files(self, file_paths):
        """Объединение нескольких Excel/CSV файлов"""
        dataframes = []
        merge_info = {
            'total_files': len(file_paths),
            'file_names': [],
            'total_rows': 0,
            'columns_found': set()
        }
        
        for file_path in file_paths:
            # Определяем формат файла
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path, encoding='utf-8')
            else:
                df = pd.read_excel(file_path)
            
            file_name = os.path.basename(file_path)
            merge_info['file_names'].append(file_name)
            merge_info['total_rows'] += len(df)
            merge_info['columns_found'].update(df.columns.tolist())
            
            dataframes.append(df)
        
        # Объединяем все DataFrame
        merged_df = pd.concat(dataframes, ignore_index=True)
        merge_info['total_columns'] = len(merged_df.columns)
        merge_info['columns_found'] = list(merge_info['columns_found'])
        
        return merged_df, merge_info