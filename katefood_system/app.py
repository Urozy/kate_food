"""
Система умного планирования питания KateFood - упрощенная версия
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
import os
from datetime import datetime, date
import hashlib
import json

app = Flask(__name__)
app.secret_key = 'dev-secret-key-change-in-production'
app.config['DATABASE'] = 'katefood.db'

# Создание базы данных
def init_db():
    """Инициализация базы данных"""
    conn = sqlite3.connect(app.config['DATABASE'])
    cursor = conn.cursor()

    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            birth_date DATE,
            height REAL,
            weight REAL,
            target_weight REAL,
            activity_level TEXT DEFAULT 'medium',
            main_goal TEXT DEFAULT 'weight_loss',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица приемов пищи
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            meal_type TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            calories INTEGER DEFAULT 0,
            proteins REAL DEFAULT 0,
            fats REAL DEFAULT 0,
            carbs REAL DEFAULT 0,
            meal_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Таблица целей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            goal_type TEXT NOT NULL,
            start_value REAL DEFAULT 0,
            target_value REAL NOT NULL,
            current_value REAL DEFAULT 0,
            unit TEXT,
            progress INTEGER DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Таблица достижений
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            icon TEXT,
            achieved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Таблица дневной статистики
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date DATE DEFAULT CURRENT_DATE,
            calories_consumed INTEGER DEFAULT 0,
            calories_target INTEGER DEFAULT 2000,
            proteins_consumed REAL DEFAULT 0,
            proteins_target REAL DEFAULT 80,
            fats_consumed REAL DEFAULT 0,
            fats_target REAL DEFAULT 65,
            carbs_consumed REAL DEFAULT 0,
            carbs_target REAL DEFAULT 250,
            water_consumed REAL DEFAULT 0,
            water_target REAL DEFAULT 2.5,
            steps INTEGER DEFAULT 0,
            steps_target INTEGER DEFAULT 10000,
            UNIQUE(user_id, date)
        )
    ''')

    # Таблица рекомендаций
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT,
            priority INTEGER DEFAULT 1,
            icon TEXT,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    conn.commit()
    conn.close()

def get_db():
    """Получение соединения с базой данных"""
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    """Хеширование пароля"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_test_user():
    """Создание тестового пользователя"""
    conn = get_db()
    cursor = conn.cursor()

    # Проверяем, существует ли пользователь
    cursor.execute('SELECT id FROM users WHERE email = ?', ('kate_rub@example.com',))
    user = cursor.fetchone()

    if not user:
        # Создаем тестового пользователя
        cursor.execute('''
            INSERT INTO users (email, password, first_name, last_name, birth_date, height, weight, target_weight)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            'kate_rub@example.com',
            hash_password('123456'),
            'Катюшка',
            'Рублевская',
            '2005-11-25',
            172,
            72,
            68
        ))

        user_id = cursor.lastrowid

        # Создаем цели для пользователя
        goals = [
            ('Снижение веса', 'weight_loss', 72, 68, 0, 'кг', 35),
            ('Набор мышечной массы', 'muscle_gain', 15, 18, 0, 'кг', 60),
            ('Соблюдение рациона', 'diet_streak', 0, 20, 17, 'дней', 85),
            ('Питьевой режим', 'water_streak', 0, 20, 14, 'дней', 70),
            ('10,000 шагов в день', 'steps_streak', 0, 20, 11, 'дней', 55)
        ]

        for goal in goals:
            cursor.execute('''
                INSERT INTO goals (user_id, name, goal_type, start_value, target_value, current_value, unit, progress)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, *goal))

        # Создаем достижения
        achievements = [
            ('Неделя без срывов', '7 дней подряд соблюдаете рацион', '🏆'),
            ('Цель по воде', '5 дней подряд выпиваете норму', '⭐'),
            ('Активный образ жизни', 'Достигли 10,000 шагов 3 раза', '💪')
        ]

        for achievement in achievements:
            cursor.execute('''
                INSERT INTO achievements (user_id, title, description, icon)
                VALUES (?, ?, ?, ?)
            ''', (user_id, *achievement))

        # Создаем дневную статистику
        today = date.today().isoformat()
        cursor.execute('''
            INSERT OR IGNORE INTO daily_stats (user_id, date, calories_consumed, proteins_consumed, fats_consumed, carbs_consumed, water_consumed, steps)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, today, 1450, 65, 45, 180, 1.5, 6500))

        # Создаем примерные приемы пищи
        meals = [
            ('breakfast', 'Завтрак', 'Овсянка с ягодами, яйцо вареное, зеленый чай', 350, 18, 12, 45),
            ('snack', 'Перекус', 'Яблоко, горсть орехов', 200, 5, 14, 20),
            ('lunch', 'Обед', 'Куриная грудка, гречка, овощной салат', 500, 35, 15, 55),
            ('snack', 'Полдник', 'Творог 2%, ягоды', 150, 15, 4, 12)
        ]

        for i, meal in enumerate(meals):
            meal_time = f'2024-01-01 {8+i*3}:00:00'  # Примерное время
            cursor.execute('''
                INSERT INTO meals (user_id, meal_type, name, description, calories, proteins, fats, carbs, meal_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, *meal, meal_time))

        # Создаем рекомендации для тестового пользователя
        sample_recommendations = [
            ('Рекомендация дня', 'Для достижения вашей цели по снижению веса рекомендуем увеличить потребление белка на 10г в день. Добавьте в рацион нежирную рыбу или птицу в обед.', 'nutrition', 5, '💡', 1),
            ('Сбалансированный рацион', 'Ваш рацион хорошо сбалансирован по макронутриентам. Соотношение белков, жиров и углеводов близко к оптимальному (25%/30%/45%). Продолжайте в том же духе!', 'nutrition', 4, '🥗', 1),
            ('Питьевой режим', 'Не забывайте про воду! До конца дня нужно выпить еще 1 литр. Рекомендуем выпивать по стакану воды каждый час. Установите напоминание в приложении.', 'water', 3, '💧', 1),
            ('Физическая активность', 'Отличная активность сегодня! Для ускорения достижения цели рекомендуем добавить 20 минут кардио 3 раза в неделю.', 'activity', 3, '🏃', 1),
            ('Время приема пищи', 'Вы соблюдаете оптимальные интервалы между приемами пищи (3-4 часа). Это помогает поддерживать стабильный уровень энергии в течение дня.', 'general', 2, '🍽️', 1),
            ('Прогресс за неделю', 'За последнюю неделю вы потеряли 0.5 кг - это здоровый и устойчивый темп. При таком прогрессе вы достигнете целевого веса через 8 недель.', 'goals', 4, '📊', 1)
        ]

        for rec in sample_recommendations:
            cursor.execute('''
                INSERT INTO recommendations (user_id, title, content, category, priority, icon, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, *rec))

        conn.commit()
        print("Тестовый пользователь создан")

    conn.close()

# Инициализация базы данных
init_db()
create_test_user()

# Декоратор для проверки авторизации
def login_required(f):
    """Декоратор для проверки авторизации"""
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Пожалуйста, войдите в систему', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Контекстный процессор для шаблонов
@app.context_processor
def utility_processor():
    def get_category_name(category):
        categories = {
            'nutrition': 'Питание',
            'activity': 'Активность',
            'water': 'Вода',
            'general': 'Общее',
            'goals': 'Цели'
        }
        return categories.get(category, category)
    return dict(get_category_name=get_category_name)

# Маршруты
@app.route('/')
def index():
    """Главная страница"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Страница авторизации"""
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        conn = get_db()
        cursor = conn.cursor()

        # Ищем пользователя
        cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        user = cursor.fetchone()

        if user and user['password'] == hash_password(password):
            session['user_id'] = user['id']
            session['user_email'] = user['email']
            session['user_name'] = f"{user['first_name']} {user['last_name']}"
            flash('Вход выполнен успешно!', 'success')
            conn.close()
            return redirect(url_for('dashboard'))
        else:
            flash('Неверный email или пароль', 'danger')

        conn.close()

    return render_template('login.html')

@app.route('/logout')
def logout():
    """Выход из системы"""
    session.clear()
    flash('Вы успешно вышли из системы', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Главная страница приложения"""
    conn = get_db()
    cursor = conn.cursor()

    # Получаем статистику за сегодня
    today = date.today().isoformat()
    cursor.execute('''
        SELECT * FROM daily_stats 
        WHERE user_id = ? AND date = ?
    ''', (session['user_id'], today))

    stats = cursor.fetchone()
    if not stats:
        # Создаем новую запись
        cursor.execute('''
            INSERT INTO daily_stats (user_id, date) 
            VALUES (?, ?)
        ''', (session['user_id'], today))
        conn.commit()
        stats = cursor.execute('SELECT * FROM daily_stats WHERE user_id = ? AND date = ?',
                              (session['user_id'], today)).fetchone()

    # Получаем цели
    cursor.execute('SELECT * FROM goals WHERE user_id = ? AND is_active = 1', (session['user_id'],))
    goals = cursor.fetchall()

    # Получаем достижения
    cursor.execute('SELECT * FROM achievements WHERE user_id = ?', (session['user_id'],))
    achievements = cursor.fetchall()

    # Получаем приемы пищи за сегодня
    cursor.execute('''
        SELECT * FROM meals 
        WHERE user_id = ? AND DATE(meal_time) = ?
        ORDER BY meal_time
    ''', (session['user_id'], today))
    meals = cursor.fetchall()

    conn.close()

    return render_template('dashboard.html',
                         user_name=session.get('user_name'),
                         stats=stats,
                         goals=goals,
                         achievements=achievements,
                         meals=meals,
                         today=date.today().strftime('%d.%m.%Y'))

@app.route('/profile')
@login_required
def profile():
    """Страница профиля"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()

    # Подсчитываем статистику
    cursor.execute('SELECT COUNT(*) FROM meals WHERE user_id = ?', (session['user_id'],))
    meals_count = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM achievements WHERE user_id = ?', (session['user_id'],))
    achievements_count = cursor.fetchone()[0]

    # Дни в системе
    cursor.execute('SELECT created_at FROM users WHERE id = ?', (session['user_id'],))
    created_at = cursor.fetchone()['created_at']
    created_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
    days_in_system = (datetime.now() - created_date).days + 1

    conn.close()

    return render_template('profile.html',
                         user=user,
                         meals_count=meals_count,
                         achievements_count=achievements_count,
                         days_in_system=days_in_system)

@app.route('/diary')
@login_required
def diary():
    """Страница дневника питания"""
    conn = get_db()
    cursor = conn.cursor()

    # Получаем приемы пищи за сегодня
    today = date.today().isoformat()
    cursor.execute('''
        SELECT * FROM meals 
        WHERE user_id = ? AND DATE(meal_time) = ?
        ORDER BY meal_time
    ''', (session['user_id'], today))
    meals = cursor.fetchall()

    # Группируем по типам приема пищи
    meals_by_type = {
        'breakfast': [],
        'lunch': [],
        'dinner': [],
        'snack': []
    }

    for meal in meals:
        meals_by_type[meal['meal_type']].append(meal)

    conn.close()

    return render_template('diary.html',
                         user_name=session.get('user_name'),
                         meals_by_type=meals_by_type,
                         today=date.today().strftime('%d.%m.%Y'))

def create_sample_recommendations(user_id):
    """Создание примерных рекомендаций для пользователя"""
    conn = get_db()
    cursor = conn.cursor()

    sample_recommendations = [
        {
            'title': 'Рекомендация дня',
            'content': 'Для достижения вашей цели по снижению веса рекомендуем увеличить потребление белка на 10г в день. Добавьте в рацион нежирную рыбу или птицу в обед.',
            'category': 'nutrition',
            'priority': 5,
            'icon': '💡'
        },
        {
            'title': 'Сбалансированный рацион',
            'content': 'Ваш рацион хорошо сбалансирован по макронутриентам. Соотношение белков, жиров и углеводов близко к оптимальному (25%/30%/45%). Продолжайте в том же духе!',
            'category': 'nutrition',
            'priority': 4,
            'icon': '🥗'
        },
        {
            'title': 'Питьевой режим',
            'content': 'Не забывайте про воду! До конца дня нужно выпить еще 1 литр. Рекомендуем выпивать по стакану воды каждый час. Установите напоминание в приложении.',
            'category': 'water',
            'priority': 3,
            'icon': '💧'
        },
        {
            'title': 'Физическая активность',
            'content': 'Отличная активность сегодня! Для ускорения достижения цели рекомендуем добавить 20 минут кардио 3 раза в неделю.',
            'category': 'activity',
            'priority': 3,
            'icon': '🏃'
        },
        {
            'title': 'Время приема пищи',
            'content': 'Вы соблюдаете оптимальные интервалы между приемами пищи (3-4 часа). Это помогает поддерживать стабильный уровень энергии в течение дня.',
            'category': 'general',
            'priority': 2,
            'icon': '🍽️'
        },
        {
            'title': 'Прогресс за неделю',
            'content': 'За последнюю неделю вы потеряли 0.5 кг - это здоровый и устойчивый темп. При таком прогрессе вы достигнете целевого веса через 8 недель.',
            'category': 'goals',
            'priority': 4,
            'icon': '📊'
        }
    ]

    for rec in sample_recommendations:
        cursor.execute('''
            INSERT INTO recommendations (user_id, title, content, category, priority, icon, is_active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
        ''', (user_id, rec['title'], rec['content'], rec['category'], rec['priority'], rec['icon']))

    conn.commit()

    # Получаем только что созданные рекомендации
    cursor.execute('''
        SELECT * FROM recommendations 
        WHERE user_id = ? 
        ORDER BY priority DESC, created_at DESC
    ''', (user_id,))

    recommendations_list = cursor.fetchall()
    conn.close()

    return recommendations_list

@app.route('/recommendations')
@login_required
def recommendations():
    """Страница рекомендаций"""
    conn = get_db()
    cursor = conn.cursor()

    # Получаем рекомендации для пользователя
    cursor.execute('''
        SELECT * FROM recommendations 
        WHERE user_id = ? AND is_active = 1
        ORDER BY priority DESC, created_at DESC
    ''', (session['user_id'],))

    recommendations_list = cursor.fetchall()

    # Если нет рекомендаций, создаем примерные
    if not recommendations_list:
        recommendations_list = create_sample_recommendations(session['user_id'])

    conn.close()

    return render_template('recommendations.html',
                         user_name=session.get('user_name'),
                         recommendations=recommendations_list)

# API endpoints



@app.route('/goals')
@login_required
def goals():
    """Страница личных целей"""
    conn = get_db()
    cursor = conn.cursor()

    # Получаем цели пользователя
    cursor.execute('''
        SELECT * FROM goals 
        WHERE user_id = ? AND is_active = 1
        ORDER BY 
            CASE goal_type 
                WHEN 'weight_loss' THEN 1
                WHEN 'muscle_gain' THEN 2
                WHEN 'diet_streak' THEN 3
                WHEN 'water_streak' THEN 4
                WHEN 'steps_streak' THEN 5
                ELSE 6
            END
    ''', (session['user_id'],))

    goals_list = cursor.fetchall()

    # Вычисляем прогресс для каждой цели
    goals_with_progress = []
    for goal in goals_list:
        goal_dict = dict(goal)

        # Рассчитываем прогресс в процентах
        start_val = goal['start_value']
        target_val = goal['target_value']
        current_val = goal['current_value']

        if target_val > start_val:
            progress_percent = ((current_val - start_val) / (target_val - start_val)) * 100
        else:
            progress_percent = 0

        goal_dict['progress_percent'] = min(100, max(0, round(progress_percent, 1)))

        # Рассчитываем оставшееся значение
        if target_val > start_val:
            remaining = target_val - current_val
        else:
            remaining = current_val - target_val

        goal_dict['remaining'] = max(0, round(remaining, 1))

        goals_with_progress.append(goal_dict)

    conn.close()

    return render_template('goals.html',
                           user_name=session.get('user_name'),
                           goals=goals_with_progress)



# Добавим API для работы с целями
@app.route('/api/goal/<int:goal_id>/update', methods=['POST'])
@login_required
def update_goal_progress(goal_id):
    """Обновление прогресса цели"""
    try:
        data = request.get_json()
        current_value = data.get('current_value')

        if current_value is None:
            return jsonify({
                'success': False,
                'message': 'Требуется значение current_value'
            }), 400

        conn = get_db()
        cursor = conn.cursor()

        # Получаем цель
        cursor.execute('SELECT * FROM goals WHERE id = ? AND user_id = ?',
                       (goal_id, session['user_id']))
        goal = cursor.fetchone()

        if not goal:
            conn.close()
            return jsonify({
                'success': False,
                'message': 'Цель не найдена'
            }), 404

        # Обновляем текущее значение
        cursor.execute('''
            UPDATE goals 
            SET current_value = ?
            WHERE id = ? AND user_id = ?
        ''', (current_value, goal_id, session['user_id']))

        # Пересчитываем прогресс
        start_val = goal['start_value']
        target_val = goal['target_value']

        if target_val > start_val:
            progress = ((current_value - start_val) / (target_val - start_val)) * 100
        else:
            progress = 0

        progress = min(100, max(0, round(progress, 1)))

        cursor.execute('''
            UPDATE goals 
            SET progress = ?
            WHERE id = ? AND user_id = ?
        ''', (progress, goal_id, session['user_id']))

        # Проверяем, достигнута ли цель
        if (target_val > start_val and current_value >= target_val) or \
                (target_val < start_val and current_value <= target_val):
            # Создаем достижение
            cursor.execute('''
                INSERT INTO achievements (user_id, title, description, icon)
                VALUES (?, ?, ?, ?)
            ''', (
                session['user_id'],
                f'Цель достигнута: {goal["name"]}',
                f'Достигнута цель "{goal["name"]}" ({current_value}/{target_val} {goal["unit"]})',
                '🏆'
            ))

            # Помечаем цель как неактивную
            cursor.execute('''
                UPDATE goals 
                SET is_active = 0
                WHERE id = ? AND user_id = ?
            ''', (goal_id, session['user_id']))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Прогресс обновлен',
            'progress': progress
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/goal/<int:goal_id>/reset', methods=['POST'])
@login_required
def reset_goal(goal_id):
    """Сброс цели"""
    try:
        conn = get_db()
        cursor = conn.cursor()

        # Сбрасываем текущее значение на начальное
        cursor.execute('''
            UPDATE goals 
            SET current_value = start_value,
                progress = 0,
                is_active = 1
            WHERE id = ? AND user_id = ?
        ''', (goal_id, session['user_id']))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Цель сброшена'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500



@app.route('/api/health')
def health_check():
    """Проверка здоровья API"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

@app.route('/api/meal', methods=['POST'])
@login_required
def add_meal_api():
    """API для добавления приема пищи"""
    try:
        data = request.get_json()

        conn = get_db()
        cursor = conn.cursor()

        # Вставляем прием пищи
        cursor.execute('''
            INSERT INTO meals (user_id, meal_type, name, description, calories, proteins, fats, carbs)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'],
            data.get('meal_type'),
            data.get('name'),
            data.get('description', ''),
            data.get('calories', 0),
            data.get('proteins', 0),
            data.get('fats', 0),
            data.get('carbs', 0)
        ))

        # Обновляем статистику
        today = date.today().isoformat()
        cursor.execute('''
            UPDATE daily_stats 
            SET calories_consumed = calories_consumed + ?,
                proteins_consumed = proteins_consumed + ?,
                fats_consumed = fats_consumed + ?,
                carbs_consumed = carbs_consumed + ?
            WHERE user_id = ? AND date = ?
        ''', (
            data.get('calories', 0),
            data.get('proteins', 0),
            data.get('fats', 0),
            data.get('carbs', 0),
            session['user_id'],
            today
        ))

        conn.commit()
        meal_id = cursor.lastrowid

        conn.close()

        return jsonify({
            'success': True,
            'message': 'Прием пищи добавлен',
            'meal_id': meal_id
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@app.route('/api/meal/<int:meal_id>', methods=['DELETE'])
@login_required
def delete_meal_api(meal_id):
    """API для удаления приема пищи"""
    try:
        conn = get_db()
        cursor = conn.cursor()

        # Получаем данные о приеме пищи перед удалением
        cursor.execute('SELECT * FROM meals WHERE id = ? AND user_id = ?',
                      (meal_id, session['user_id']))
        meal = cursor.fetchone()

        if not meal:
            conn.close()
            return jsonify({
                'success': False,
                'message': 'Прием пищи не найден'
            }), 404

        # Удаляем прием пищи
        cursor.execute('DELETE FROM meals WHERE id = ? AND user_id = ?',
                      (meal_id, session['user_id']))

        # Обновляем статистику (вычитаем удаленные значения)
        today = date.today().isoformat()
        cursor.execute('''
            UPDATE daily_stats 
            SET calories_consumed = calories_consumed - ?,
                proteins_consumed = proteins_consumed - ?,
                fats_consumed = fats_consumed - ?,
                carbs_consumed = carbs_consumed - ?
            WHERE user_id = ? AND date = ?
        ''', (
            meal['calories'],
            meal['proteins'],
            meal['fats'],
            meal['carbs'],
            session['user_id'],
            today
        ))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Прием пищи удален'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@app.route('/api/recommendations/generate', methods=['POST'])
@login_required
def generate_recommendations_api():
    """Генерация новых рекомендаций"""
    try:
        # Удаляем старые рекомендации
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute('DELETE FROM recommendations WHERE user_id = ?', (session['user_id'],))

        # Создаем новые рекомендации
        create_sample_recommendations(session['user_id'])

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Новые рекомендации сгенерированы'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@app.route('/api/recommendation/<int:rec_id>/read', methods=['POST'])
@login_required
def mark_recommendation_read(rec_id):
    """Отметка рекомендации как прочитанной"""
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE recommendations 
            SET is_active = 0 
            WHERE id = ? AND user_id = ?
        ''', (rec_id, session['user_id']))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Рекомендация отмечена как прочитанная'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

# Запуск приложения
if __name__ == '__main__':
    print("=" * 50)
    print("Запуск системы KateFood...")
    print("Адрес: http://localhost:5000")
    print("Тестовый пользователь: kate_rub@example.com / 123456")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)