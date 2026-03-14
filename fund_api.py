"""
天天基金 API 封装模块
用于获取场外基金的实时估值和基本信息
"""

import requests
import re
import json
from typing import Optional, Dict, List


class FundAPI:
    """天天基金API封装类"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'http://fund.eastmoney.com/'
        }
        self.timeout = 10

    def get_fund_estimate(self, code: str) -> Optional[Dict]:
        """
        获取基金实时估值

        Args:
            code: 基金代码

        Returns:
            包含估值信息的字典，失败返回None
        """
        url = f'http://fundgz.1234567.com.cn/js/{code}.js'
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.encoding = 'utf-8'
            text = response.text

            # 解析JSONP响应: jsonpgz({"fundcode":"000001","...})
            match = re.search(r'jsonpgz\((.*)\)', text)
            if match:
                data = json.loads(match.group(1))
                return {
                    'code': data.get('fundcode', ''),
                    'name': data.get('name', ''),
                    'jzrq': data.get('jzrq', ''),  # 净值日期
                    'dwjz': data.get('dwjz', ''),  # 单位净值
                    'gsz': data.get('gsz', ''),     # 估算净值
                    'gszzl': data.get('gszzl', ''), # 估算涨跌幅
                    'gztime': data.get('gztime', '') # 估值时间
                }
        except Exception as e:
            print(f"获取基金估值失败: {e}")
        return None

    def get_fund_info(self, code: str) -> Optional[Dict]:
        """
        获取基金详细信息

        Args:
            code: 基金代码

        Returns:
            包含基金信息的字典，失败返回None
        """
        url = f'http://fund.eastmoney.com/pingzhongdata/{code}.js'
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.encoding = 'utf-8'
            text = response.text

            # 提取基金名称
            name_match = re.search(r'var\s+fS_name\s*=\s*"([^"]+)"', text)
            # 提取基金类型
            type_match = re.search(r'var\s+fund_type\s*=\s*"([^"]+)"', text)

            return {
                'code': code,
                'name': name_match.group(1) if name_match else '',
                'type': type_match.group(1) if type_match else ''
            }
        except Exception as e:
            print(f"获取基金信息失败: {e}")
        return None

    def search_fund(self, keyword: str, max_results: int = 20) -> List[Dict]:
        """
        搜索基金

        Args:
            keyword: 搜索关键词（基金代码或名称）
            max_results: 最大返回数量

        Returns:
            基金列表
        """
        url = 'http://fundsuggest.eastmoney.com/FundSearch/api/FundSearchAPI.ashx'
        params = {
            'm': '1',
            'key': keyword,
            'pagesize': max_results
        }

        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=self.timeout)
            response.encoding = 'utf-8'
            data = response.json()

            results = []
            datas = data.get('Datas', [])
            for item in datas:
                fund_info = item.get('FundBaseInfo', {})
                results.append({
                    'code': item.get('CODE', ''),
                    'name': item.get('NAME', ''),
                    'type': fund_info.get('FTYPE', ''),
                    'pinyin': item.get('JP', '')
                })
            return results
        except Exception as e:
            print(f"搜索基金失败: {e}")
        return []

    def get_batch_estimates(self, codes: List[str]) -> List[Dict]:
        """
        批量获取基金估值

        Args:
            codes: 基金代码列表

        Returns:
            估值信息列表
        """
        results = []
        for code in codes:
            estimate = self.get_fund_estimate(code)
            if estimate:
                results.append(estimate)
        return results

    def get_market_index(self) -> List[Dict]:
        """
        获取大盘指数（上证指数、深证成指、创业板指、科创50）

        Returns:
            指数列表
        """
        # 主要指数代码
        indices = [
            ('sh000001', '上证指数'),
            ('sz399001', '深证成指'),
            ('sz399006', '创业板指'),
            ('sh000688', '科创50')
        ]

        results = []
        for code, name in indices:
            url = f'http://push2.eastmoney.com/api/qt/stock/get'
            params = {
                'secid': f"{'0' if code.startswith('sz') else '1'}.{code[2:]}",
                'fields': 'f43,f44,f45,f46,f47,f48,f50,f51,f52,f169,f170'
            }

            try:
                response = requests.get(url, params=params, headers=self.headers, timeout=self.timeout)
                data = response.json()

                if data and 'data' in data and data['data']:
                    d = data['data']
                    # f43: 当前价, f169: 涨跌幅, f170: 涨跌额
                    price = d.get('f43', 0) / 100 if d.get('f43') else 0
                    change_pct = d.get('f169', 0) / 100 if d.get('f169') else 0
                    change = d.get('f170', 0) / 100 if d.get('f170') else 0

                    results.append({
                        'code': code,
                        'name': name,
                        'price': round(price, 2),
                        'change_pct': round(change_pct, 2),
                        'change': round(change, 2)
                    })
            except Exception as e:
                print(f"获取{name}失败: {e}")

        return results

    def get_fund_history(self, code: str, days: int = 30) -> List[Dict]:
        """
        获取基金历史净值数据

        Args:
            code: 基金代码
            days: 获取天数

        Returns:
            历史净值列表
        """
        url = f'http://api.fund.eastmoney.com/f10/lsjz'
        params = {
            'fundCode': code,
            'pageIndex': 1,
            'pageSize': days,
            'assetType': 'JJ'
        }

        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=self.timeout)
            data = response.json()

            if data and 'Data' in data and 'LSJZList' in data['Data']:
                results = []
                for item in data['Data']['LSJZList']:
                    results.append({
                        'date': item.get('FSRQ', ''),
                        'nav': item.get('DWJZ', ''),
                        'change': item.get('JZZZL', '')
                    })
                return results
        except Exception as e:
            print(f"获取基金历史数据失败: {e}")
        return []


# 创建全局实例
fund_api = FundAPI()