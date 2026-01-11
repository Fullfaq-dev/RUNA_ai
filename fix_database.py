#!/usr/bin/env python3
"""
Скрипт для исправления схемы базы данных - добавляет отсутствующую колонку first_name
"""
import sqlite3
import os

def fix_database():
    # API и Bot используют одну базу данных
    db_path = "apps/bot/.data/dev.sqlite3"
    
    if not os.path.exists(db_path):
        print(f"База данных не найдена: {db_path}")
        return False
        
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Проверяем текущую схему
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        print(f"Текущие колонки в таблице users: {columns}")
        
        # Добавляем отсутствующую колонку first_name если её нет
        if 'first_name' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN first_name VARCHAR(255);")
            print("✅ Добавлена колонка first_name")
        else:
            print("⚠️ Колонка first_name уже существует")
            
        # Добавляем другие возможные отсутствующие колонки
        missing_columns = {
            'last_name': 'VARCHAR(255)',
            'username': 'VARCHAR(255)',
            'balance': 'INTEGER DEFAULT 0',
            'token': 'VARCHAR(64)',  # КРИТИЧЕСКИ ВАЖНО для авторизации
            'preferred_text_model_id': 'VARCHAR(128) DEFAULT "gpt-5"',  # Из модели User строка 18
            'text_instruction': 'TEXT',  # Из модели User строка 19
            'active_dialog_id': 'VARCHAR(36)',  # UUID field
            'balance_tokens': 'BIGINT DEFAULT 0'  # Из модели User строка 23
        }
        
        for col_name, col_type in missing_columns.items():
            if col_name not in columns:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type};")
                print(f"✅ Добавлена колонка {col_name}")
        
        conn.commit()
        
        # Проверяем финальную схему
        cursor.execute("PRAGMA table_info(users)")
        final_columns = [col[1] for col in cursor.fetchall()]
        print(f"Финальные колонки: {final_columns}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

if __name__ == "__main__":
    print("🔧 Исправление схемы базы данных...")
    success = fix_database()
    if success:
        print("✅ База данных исправлена!")
    else:
        print("❌ Не удалось исправить базу данных")