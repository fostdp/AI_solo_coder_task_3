from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cell_game.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


class GameRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    score = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    time_spent = db.Column(db.Integer, nullable=False)
    user_answers = db.Column(db.Text, nullable=False)
    correct_answers = db.Column(db.Text, nullable=False)


class GameState:
    def __init__(self):
        self.current_game_id = None
        self.start_time = None
        self.user_placements = {}

    def reset(self):
        self.current_game_id = None
        self.start_time = None
        self.user_placements = {}


game_state = GameState()

ORGANELLES = [
    {
        'id': 'nucleus',
        'name': '细胞核',
        'description': '控制细胞的生长、代谢和繁殖，含有遗传物质DNA，是细胞的控制中心。',
        'target_x': 200,
        'target_y': 200,
        'target_radius': 35
    },
    {
        'id': 'mitochondria',
        'name': '线粒体',
        'description': '进行呼吸作用的主要场所，将有机物分解成二氧化碳和水，释放能量供细胞利用。',
        'target_x': 120,
        'target_y': 120,
        'target_radius': 25
    },
    {
        'id': 'chloroplast',
        'name': '叶绿体',
        'description': '进行光合作用的场所，利用光能将二氧化碳和水转化为有机物和氧气。',
        'target_x': 280,
        'target_y': 120,
        'target_radius': 28
    },
    {
        'id': 'cell_membrane',
        'name': '细胞膜',
        'description': '控制物质进出细胞，维持细胞内部环境的稳定。',
        'target_x': 200,
        'target_y': 50,
        'target_radius': 30
    },
    {
        'id': 'cytoplasm',
        'name': '细胞质',
        'description': '细胞内的胶状物质，是细胞进行新陈代谢的主要场所。',
        'target_x': 200,
        'target_y': 320,
        'target_radius': 30
    },
    {
        'id': 'vacuole',
        'name': '液泡',
        'description': '储存水分、糖分和色素等物质，维持细胞的渗透压。',
        'target_x': 300,
        'target_y': 280,
        'target_radius': 28
    }
]


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/organelles')
def get_organelles():
    return jsonify({
        'success': True,
        'data': ORGANELLES
    })


@app.route('/api/game/start', methods=['POST'])
def start_game():
    game_state.reset()
    game_state.start_time = datetime.utcnow()
    return jsonify({
        'success': True,
        'message': '游戏已开始',
        'organelles': ORGANELLES
    })


@app.route('/api/game/reset', methods=['POST'])
def reset_game():
    game_state.reset()
    game_state.start_time = datetime.utcnow()
    return jsonify({
        'success': True,
        'message': '游戏已重置'
    })


@app.route('/api/game/place', methods=['POST'])
def place_organelle():
    data = request.json
    organelle_id = data.get('organelle_id')
    x = data.get('x')
    y = data.get('y')

    if not organelle_id or x is None or y is None:
        return jsonify({
            'success': False,
            'message': '缺少必要参数'
        }), 400

    organelle = next((o for o in ORGANELLES if o['id'] == organelle_id), None)
    if not organelle:
        return jsonify({
            'success': False,
            'message': '无效的细胞器ID'
        }), 400

    distance = ((x - organelle['target_x']) ** 2 + (y - organelle['target_y']) ** 2) ** 0.5
    is_correct = distance < organelle['target_radius'] + 20

    game_state.user_placements[organelle_id] = {
        'x': x,
        'y': y,
        'is_correct': is_correct,
        'organelle': organelle
    }

    return jsonify({
        'success': True,
        'is_correct': is_correct,
        'description': organelle['description'] if is_correct else None,
        'correct_position': {
            'x': organelle['target_x'],
            'y': organelle['target_y']
        } if not is_correct else None
    })


@app.route('/api/game/finish', methods=['POST'])
def finish_game():
    if game_state.start_time is None:
        return jsonify({
            'success': False,
            'message': '游戏尚未开始'
        }), 400

    end_time = datetime.utcnow()
    time_spent = int((end_time - game_state.start_time).total_seconds())

    correct_count = sum(1 for p in game_state.user_placements.values() if p['is_correct'])
    total_count = len(ORGANELLES)

    user_answers = {
        o['id']: {
            'placed': o['id'] in game_state.user_placements,
            'position': game_state.user_placements.get(o['id'], {}).get('position'),
            'is_correct': game_state.user_placements.get(o['id'], {}).get('is_correct', False)
        }
        for o in ORGANELLES
    }

    correct_answers = {
        o['id']: {
            'position': {'x': o['target_x'], 'y': o['target_y']}
        }
        for o in ORGANELLES
    }

    record = GameRecord(
        score=correct_count,
        total=total_count,
        time_spent=time_spent,
        user_answers=json.dumps(user_answers, ensure_ascii=False),
        correct_answers=json.dumps(correct_answers, ensure_ascii=False)
    )
    db.session.add(record)
    db.session.commit()

    return jsonify({
        'success': True,
        'score': correct_count,
        'total': total_count,
        'time_spent': time_spent,
        'user_answers': user_answers,
        'correct_answers': correct_answers,
        'message': f'游戏完成！得分：{correct_count}/{total_count}'
    })


@app.route('/api/records')
def get_records():
    records = GameRecord.query.order_by(GameRecord.created_at.desc()).all()
    result = []
    for r in records:
        result.append({
            'id': r.id,
            'created_at': r.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'score': r.score,
            'total': r.total,
            'time_spent': r.time_spent,
            'user_answers': json.loads(r.user_answers),
            'correct_answers': json.loads(r.correct_answers)
        })
    return jsonify({
        'success': True,
        'data': result
    })


@app.route('/api/records', methods=['DELETE'])
def clear_records():
    try:
        db.session.query(GameRecord).delete()
        db.session.commit()
        return jsonify({
            'success': True,
            'message': '所有记录已清空'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'清空失败：{str(e)}'
        }), 500


with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
