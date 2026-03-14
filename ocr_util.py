"""
OCR 识别模块
使用 PaddleOCR 识别持仓截图
"""

import re
import os
from typing import List, Dict, Optional

# 延迟加载 OCR 模型
_ocr = None


def get_ocr():
    """获取 OCR 实例（延迟加载）"""
    global _ocr
    if _ocr is None:
        from paddleocr import PaddleOCR
        # 使用轻量级模型，支持中英文
        _ocr = PaddleOCR(
            use_angle_cls=True,
            lang='ch',
            use_gpu=False,
            show_log=False
        )
    return _ocr


def recognize_image(image_path: str) -> List[str]:
    """
    识别图片中的文字

    Args:
        image_path: 图片路径

    Returns:
        识别出的文字列表
    """
    try:
        ocr = get_ocr()
        result = ocr.ocr(image_path, cls=True)

        texts = []
        if result and result[0]:
            for line in result[0]:
                if line and len(line) >= 2:
                    text = line[1][0]  # 获取识别的文字
                    texts.append(text)

        return texts
    except Exception as e:
        print(f"OCR识别失败: {e}")
        return []


def extract_fund_code(text: str) -> Optional[str]:
    """从文本中提取基金代码（6位数字）"""
    # 匹配6位数字，前后不能有其他数字
    match = re.search(r'(?<!\d)(\d{6})(?!\d)', text)
    if match:
        return match.group(1)
    return None


def extract_amount(text: str) -> Optional[float]:
    """从文本中提取金额"""
    # 匹配金额格式：如 "1.23万"、"1234.56元"、"1,234.56"
    text = text.replace(',', '')

    # 匹配 "X.XX万"
    match = re.search(r'(\d+\.?\d*)\s*万', text)
    if match:
        return float(match.group(1)) * 10000

    # 匹配 "X.XX元" 或纯数字金额
    match = re.search(r'(\d+\.?\d*)\s*(元|块)?', text)
    if match:
        return float(match.group(1))

    return None


def parse_holdings_from_texts(texts: List[str]) -> List[Dict]:
    """
    从OCR识别的文字中解析持仓信息

    Args:
        texts: OCR识别的文字列表

    Returns:
        持仓信息列表
    """
    holdings = []
    current_fund = None

    for i, text in enumerate(texts):
        text = text.strip()
        if not text:
            continue

        # 尝试提取基金代码
        code = extract_fund_code(text)

        if code and len(code) == 6:
            # 如果找到新的基金代码，保存之前的记录
            if current_fund and current_fund.get('code'):
                holdings.append(current_fund)

            # 获取基金名称（通常是代码前一行的文字，或者是同一行代码前面的文字）
            name = ''
            if i > 0:
                prev_text = texts[i - 1].strip()
                # 前一行不是数字的话可能是名称
                if not re.match(r'^[\d\.%\s]+$', prev_text) and len(prev_text) > 2:
                    name = prev_text

            current_fund = {
                'code': code,
                'name': name,
                'amount': 0,
                'shares': 0,
                'raw_text': [text]
            }
        elif current_fund:
            # 尝试提取金额
            current_fund['raw_text'].append(text)

            # 提取金额关键词附近的数据
            if any(kw in text for kw in ['持有金额', '持仓金额', '市值', '持有市值', '持仓市值']):
                amount = extract_amount(text)
                if amount:
                    current_fund['amount'] = amount
            elif any(kw in text for kw in ['持有份额', '份额']):
                shares = extract_amount(text)
                if shares:
                    current_fund['shares'] = shares
            elif current_fund['amount'] == 0:
                # 尝试直接提取金额（没有关键词的情况）
                amount = extract_amount(text)
                if amount and amount > 100:  # 假设金额大于100才有效
                    current_fund['amount'] = amount

    # 保存最后一条记录
    if current_fund and current_fund.get('code'):
        holdings.append(current_fund)

    return holdings


def recognize_holdings(image_path: str) -> Dict:
    """
    识别持仓截图

    Args:
        image_path: 图片路径

    Returns:
        {
            'success': bool,
            'holdings': List[Dict],
            'raw_texts': List[str],
            'message': str
        }
    """
    if not os.path.exists(image_path):
        return {
            'success': False,
            'holdings': [],
            'raw_texts': [],
            'message': '图片文件不存在'
        }

    # OCR 识别
    texts = recognize_image(image_path)

    if not texts:
        return {
            'success': False,
            'holdings': [],
            'raw_texts': [],
            'message': '未能识别出文字内容'
        }

    # 解析持仓信息
    holdings = parse_holdings_from_texts(texts)

    # 过滤无效记录
    valid_holdings = [h for h in holdings if h.get('code') and (h.get('amount') > 0 or h.get('shares') > 0)]

    return {
        'success': len(valid_holdings) > 0,
        'holdings': valid_holdings,
        'raw_texts': texts,
        'message': f'识别到 {len(valid_holdings)} 条持仓记录' if valid_holdings else '未能识别出持仓信息'
    }


if __name__ == '__main__':
    # 测试
    import sys
    if len(sys.argv) > 1:
        result = recognize_holdings(sys.argv[1])
        print(f"识别结果: {result['message']}")
        for h in result['holdings']:
            print(f"  {h['code']} - {h['name']} - 金额: {h['amount']} - 份额: {h['shares']}")
        print("\n原始文字:")
        for t in result['raw_texts']:
            print(f"  {t}")