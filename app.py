"""
A股场外基金实时估值 Web 应用
功能：实时估值、持仓管理、收益计算、涨跌提醒、大盘指数
"""

from flask import Flask, render_template, jsonify, request
import json
import os
from datetime import datetime
from fund_api import fund_api

app = Flask(__name__)

# 数据文件路径
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
FUNDS_FILE = os.path.join(DATA_DIR, 'funds.json')
HOLDINGS_FILE = os.path.join(DATA_DIR, 'holdings.json')
ALERTS_FILE = os.path.join(DATA_DIR, 'alerts.json')


def load_json(filepath, default=None):
    """加载JSON文件"""
    if default is None:
        default = []
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return default


def save_json(filepath, data):
    """保存JSON文件"""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_funds():
    return load_json(FUNDS_FILE, [])


def save_funds(funds):
    save_json(FUNDS_FILE, funds)


def load_holdings():
    return load_json(HOLDINGS_FILE, {})


def save_holdings(holdings):
    save_json(HOLDINGS_FILE, holdings)


def load_alerts():
    return load_json(ALERTS_FILE, {})


def save_alerts(alerts):
    save_json(ALERTS_FILE, alerts)


@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')


@app.route('/api/funds', methods=['GET'])
def get_funds():
    """获取自选基金列表"""
    funds = load_funds()
    return jsonify({'success': True, 'data': funds})


@app.route('/api/funds', methods=['POST'])
def add_fund():
    """添加基金到自选"""
    data = request.get_json()
    code = data.get('code', '').strip()

    if not code:
        return jsonify({'success': False, 'message': '请输入基金代码'})

    # 检查是否已存在
    funds = load_funds()
    for fund in funds:
        if fund['code'] == code:
            return jsonify({'success': False, 'message': '该基金已在自选列表中'})

    # 获取基金信息
    estimate = fund_api.get_fund_estimate(code)
    if not estimate:
        return jsonify({'success': False, 'message': '未找到该基金，请检查代码是否正确'})

    # 添加到列表
    funds.append({
        'code': code,
        'name': estimate.get('name', ''),
        'add_time': estimate.get('jzrq', '')
    })
    save_funds(funds)

    return jsonify({
        'success': True,
        'message': '添加成功',
        'data': {
            'code': code,
            'name': estimate.get('name', '')
        }
    })


@app.route('/api/funds/<code>', methods=['DELETE'])
def delete_fund(code):
    """删除自选基金"""
    funds = load_funds()
    new_funds = [f for f in funds if f['code'] != code]

    if len(new_funds) == len(funds):
        return jsonify({'success': False, 'message': '未找到该基金'})

    save_funds(new_funds)
    return jsonify({'success': True, 'message': '删除成功'})


@app.route('/api/estimate/<code>')
def get_estimate(code):
    """获取单个基金实时估值"""
    estimate = fund_api.get_fund_estimate(code)
    if estimate:
        return jsonify({'success': True, 'data': estimate})
    return jsonify({'success': False, 'message': '获取估值失败'})


@app.route('/api/estimates')
def get_estimates():
    """批量获取自选基金估值"""
    funds = load_funds()
    codes = [f['code'] for f in funds]
    estimates = fund_api.get_batch_estimates(codes)
    return jsonify({'success': True, 'data': estimates})


@app.route('/api/search')
def search():
    """搜索基金"""
    keyword = request.args.get('keyword', '').strip()
    if not keyword:
        return jsonify({'success': False, 'message': '请输入搜索关键词'})

    results = fund_api.search_fund(keyword)
    return jsonify({'success': True, 'data': results})


# ==================== 大盘指数 ====================

@app.route('/api/market')
def get_market():
    """获取大盘指数"""
    indices = fund_api.get_market_index()
    return jsonify({'success': True, 'data': indices})


# ==================== 持仓管理 ====================

@app.route('/api/holdings', methods=['GET'])
def get_holdings():
    """获取所有持仓"""
    holdings = load_holdings()
    return jsonify({'success': True, 'data': holdings})


@app.route('/api/holdings/<code>', methods=['POST'])
def add_holding(code):
    """添加/更新持仓"""
    data = request.get_json()
    amount = float(data.get('amount', 0))  # 持有金额
    shares = float(data.get('shares', 0))  # 持有份额
    cost_price = float(data.get('cost_price', 0))  # 成本价

    if amount <= 0 and shares <= 0:
        return jsonify({'success': False, 'message': '请输入有效的持仓金额或份额'})

    holdings = load_holdings()

    # 获取基金信息
    estimate = fund_api.get_fund_estimate(code)
    if not estimate:
        return jsonify({'success': False, 'message': '未找到该基金'})

    # 如果没有份额但有金额，根据当前净值计算份额
    if shares <= 0 and amount > 0:
        current_nav = float(estimate.get('dwjz', 0))
        if current_nav > 0:
            shares = amount / current_nav

    # 如果没有成本价，使用当前净值
    if cost_price <= 0:
        cost_price = float(estimate.get('dwjz', 0))

    holdings[code] = {
        'code': code,
        'name': estimate.get('name', ''),
        'amount': round(amount, 2),
        'shares': round(shares, 2),
        'cost_price': round(cost_price, 4),
        'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    save_holdings(holdings)
    return jsonify({'success': True, 'message': '持仓已保存', 'data': holdings[code]})


@app.route('/api/holdings/<code>', methods=['DELETE'])
def delete_holding(code):
    """删除持仓"""
    holdings = load_holdings()
    if code in holdings:
        del holdings[code]
        save_holdings(holdings)
        return jsonify({'success': True, 'message': '持仓已删除'})
    return jsonify({'success': False, 'message': '未找到该持仓'})


@app.route('/api/profit')
def get_profit():
    """计算持仓收益"""
    holdings = load_holdings()
    if not holdings:
        return jsonify({'success': True, 'data': {'total_profit': 0, 'funds': []}})

    results = []
    total_cost = 0
    total_profit = 0
    total_today_profit = 0

    for code, holding in holdings.items():
        estimate = fund_api.get_fund_estimate(code)
        if not estimate:
            continue

        shares = holding.get('shares', 0)
        cost_price = holding.get('cost_price', 0)
        current_nav = float(estimate.get('gsz', 0) or estimate.get('dwjz', 0))
        prev_nav = float(estimate.get('dwjz', 0))
        change_pct = float(estimate.get('gszzl', 0) or 0)

        # 计算收益
        cost = shares * cost_price  # 投入成本
        current_value = shares * current_nav  # 当前市值
        profit = current_value - cost  # 累计收益
        profit_pct = (profit / cost * 100) if cost > 0 else 0  # 收益率

        # 今日收益
        today_profit = round(shares * (current_nav - prev_nav), 2)

        total_cost += cost
        total_profit += profit
        total_today_profit += today_profit

        results.append({
            'code': code,
            'name': holding.get('name', estimate.get('name', '')),
            'shares': shares,
            'cost_price': cost_price,
            'current_nav': current_nav,
            'current_value': round(current_value, 2),
            'cost': round(cost, 2),
            'profit': round(profit, 2),
            'profit_pct': round(profit_pct, 2),
            'today_profit': round(today_profit, 2),
            'change_pct': change_pct
        })

    return jsonify({
        'success': True,
        'data': {
            'total_cost': round(total_cost, 2),
            'total_profit': round(total_profit, 2),
            'total_profit_pct': round((total_profit / total_cost * 100) if total_cost > 0 else 0, 2),
            'total_today_profit': round(total_today_profit, 2),
            'funds': results
        }
    })


# ==================== 涨跌提醒 ====================

@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    """获取所有提醒设置"""
    alerts = load_alerts()
    return jsonify({'success': True, 'data': alerts})


@app.route('/api/alerts/<code>', methods=['POST'])
def set_alert(code):
    """设置涨跌提醒"""
    data = request.get_json()
    up_threshold = float(data.get('up_threshold', 0))  # 上涨提醒阈值
    down_threshold = float(data.get('down_threshold', 0))  # 下跌提醒阈值

    alerts = load_alerts()
    estimate = fund_api.get_fund_estimate(code)

    alerts[code] = {
        'code': code,
        'name': estimate.get('name', '') if estimate else code,
        'up_threshold': up_threshold,
        'down_threshold': down_threshold,
        'enabled': True
    }

    save_alerts(alerts)
    return jsonify({'success': True, 'message': '提醒已设置', 'data': alerts[code]})


@app.route('/api/alerts/<code>', methods=['DELETE'])
def delete_alert(code):
    """删除提醒"""
    alerts = load_alerts()
    if code in alerts:
        del alerts[code]
        save_alerts(alerts)
        return jsonify({'success': True, 'message': '提醒已删除'})
    return jsonify({'success': False, 'message': '未找到该提醒'})


@app.route('/api/alerts/check')
def check_alerts():
    """检查提醒（供前端轮询）"""
    alerts = load_alerts()
    triggered = []

    for code, alert in alerts.items():
        if not alert.get('enabled', False):
            continue

        estimate = fund_api.get_fund_estimate(code)
        if not estimate:
            continue

        change_pct = float(estimate.get('gszzl', 0) or 0)
        up_threshold = alert.get('up_threshold', 0)
        down_threshold = alert.get('down_threshold', 0)

        # 检查是否触发
        if up_threshold > 0 and change_pct >= up_threshold:
            triggered.append({
                'code': code,
                'name': alert.get('name', ''),
                'type': 'up',
                'threshold': up_threshold,
                'current': change_pct,
                'message': f"{alert.get('name', '')} 涨幅已达 {change_pct}%，超过设定阈值 {up_threshold}%"
            })
        elif down_threshold > 0 and change_pct <= -down_threshold:
            triggered.append({
                'code': code,
                'name': alert.get('name', ''),
                'type': 'down',
                'threshold': down_threshold,
                'current': change_pct,
                'message': f"{alert.get('name', '')} 跌幅已达 {abs(change_pct)}%，超过设定阈值 {down_threshold}%"
            })

    return jsonify({'success': True, 'data': triggered})


# ==================== 历史数据 ====================

@app.route('/api/history/<code>')
def get_history(code):
    """获取基金历史净值"""
    days = request.args.get('days', 30, type=int)
    history = fund_api.get_fund_history(code, days)
    return jsonify({'success': True, 'data': history})


# ==================== 截图识别 ====================

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')


@app.route('/api/ocr', methods=['POST'])
def ocr_upload():
    """上传截图并识别持仓"""
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': '请选择图片文件'})

    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'message': '请选择图片文件'})

    # 检查文件类型
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in allowed_extensions:
        return jsonify({'success': False, 'message': '不支持的图片格式'})

    # 保存文件
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    filename = f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    try:
        # OCR识别
        from ocr_util import recognize_holdings
        result = recognize_holdings(filepath)

        # 补充基金名称
        if result['success']:
            for holding in result['holdings']:
                if not holding.get('name') or len(holding['name']) < 2:
                    # 尝试从基金API获取名称
                    estimate = fund_api.get_fund_estimate(holding['code'])
                    if estimate:
                        holding['name'] = estimate.get('name', '')

        return jsonify({
            'success': result['success'],
            'message': result['message'],
            'data': {
                'holdings': result['holdings'],
                'raw_texts': result['raw_texts'][:20]  # 只返回前20条文字
            }
        })
    except ImportError:
        return jsonify({'success': False, 'message': 'OCR模块未安装，请先安装 PaddleOCR'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'识别失败: {str(e)}'})
    finally:
        # 清理上传的文件
        if os.path.exists(filepath):
            os.remove(filepath)


@app.route('/api/ocr/confirm', methods=['POST'])
def ocr_confirm():
    """确认识别结果并保存持仓"""
    data = request.get_json()
    holdings_data = data.get('holdings', [])

    if not holdings_data:
        return jsonify({'success': False, 'message': '没有持仓数据'})

    saved_count = 0
    holdings = load_holdings()

    for item in holdings_data:
        code = item.get('code', '')
        amount = float(item.get('amount', 0))
        shares = float(item.get('shares', 0))

        if not code or (amount <= 0 and shares <= 0):
            continue

        # 获取基金信息
        estimate = fund_api.get_fund_estimate(code)
        if not estimate:
            continue

        # 计算份额
        if shares <= 0 and amount > 0:
            current_nav = float(estimate.get('dwjz', 0))
            if current_nav > 0:
                shares = amount / current_nav

        cost_price = float(estimate.get('dwjz', 0))

        holdings[code] = {
            'code': code,
            'name': estimate.get('name', ''),
            'amount': round(amount, 2),
            'shares': round(shares, 2),
            'cost_price': round(cost_price, 4),
            'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        saved_count += 1

    if saved_count > 0:
        save_holdings(holdings)
        return jsonify({
            'success': True,
            'message': f'成功导入 {saved_count} 条持仓记录',
            'saved_count': saved_count
        })

    return jsonify({'success': False, 'message': '没有有效的持仓数据'})


if __name__ == '__main__':
    print("=" * 50)
    print("A股场外基金实时估值系统")
    print("访问地址: http://localhost:5000")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)