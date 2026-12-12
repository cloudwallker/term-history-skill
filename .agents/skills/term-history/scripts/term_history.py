#!/usr/bin/env python3
"""Local helpers for the term-history skill. No network, model API or dependencies."""
import argparse
import copy
import json
import shutil
import unicodedata
import sys
from pathlib import Path

import core


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def parser():
    result = argparse.ArgumentParser(description='深度溯源：证据、趋势和中文报告的本地工具')
    commands = result.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init', help='初始化调查')
    init.add_argument('term')
    init.add_argument('--meaning', required=True)
    init.add_argument('--alias', action='append', default=[])
    init.add_argument('--root', default=str(Path.cwd() / 'runs'))
    for name, help_text in [('resume', '开始新一轮调查并保留历史'), ('status', '查看预算、证据和待办'),
                            ('evidence', '按核验状态筛选证据'), ('chronology', '按时间范围查看证据'), ('finish', '结束本轮'), ('render', '生成报告和曲线'), ('record', '批量追加证据、日志或结论'),
                            ('import-trends', '导入真实趋势 CSV')]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument('run', help='调查目录或 investigation.json 路径')
        if name == 'chronology':
            command.add_argument('--from-date', help='包含起始年、月或日')
            command.add_argument('--earliest', type=int, help='只显示最早的 N 条有日期证据，保留未标日期的编号')
            command.add_argument('--to-date', help='包含截止年、月或日')
        if name in ('evidence', 'chronology'):
            command.add_argument('--status', choices=['candidate', 'verified', 'secondary', 'unavailable'])
            command.add_argument('--query', action='append', default=[],
                                 help='在标题和摘录中查找文字，可多次指定以要求同一证据包含所有关键词')
            command.add_argument('--matching-meaning', action='store_true', help='仅列出与本次调查词义相符的证据')
        if name == 'finish':
            command.add_argument('--reason', required=True)
        if name == 'record':
            command.add_argument('--kind', choices=['evidence', 'log', 'conclusion'], required=True)
            command.add_argument('--input', required=True, help='UTF-8 JSON 对象或数组文件')
        if name == 'import-trends':
            command.add_argument('csv')
            command.add_argument('--format', choices=['generic', 'google'], required=True)
            command.add_argument('--metadata', required=True, help='来源、指标、地域、覆盖范围等 JSON 文件')
    return result


def chronology(entries, from_date=None, to_date=None, earliest=None):
    if earliest is not None and earliest < 1:
        raise ValueError('最早证据条数必须为正整数')
    start = core.date_interval(from_date)[0] if from_date is not None else None
    end = core.date_interval(to_date)[1] if to_date is not None else None
    if start and end and start > end:
        raise ValueError('起始日期晚于截止日期')
    rows = []
    undated = []
    intervals = {}
    for item in entries:
        if not item.get('date'):
            undated.append(item['id'])
            continue
        date = core.text(item['date'], '日期')
        if date not in intervals:
            intervals[date] = core.date_interval(date)
        first, last = intervals[date]
        if (start and last < start) or (end and first > end):
            continue
        rows.append(dict(id=item['id'], date=item['date'], start=first, end=last,
                         title=item['title'], status=item['status'], url=item['url']))
    rows.sort(key=lambda row: (row['start'], row['end'], row['id']))
    return dict(evidence=rows if earliest is None else rows[:earliest], undated_ids=undated)


def execute(args):
    if args.command == 'init':
        record = core.create_run(args.root, args.term, args.meaning, args.alias)
        return dict(run_id=record['run_id'], path=record['_path'], budget=core.budget_status(record))
    record = core.load_run(args.run)
    if args.command in ('evidence', 'chronology'):
        def normalized(text):
            return unicodedata.normalize('NFKC', text).casefold().strip()

        terms = [normalized(query) for query in args.query]
        if any(not term for term in terms):
            raise ValueError('检索关键词不能为空')

        def matches(row):
            if not terms:
                return True
            fields = [normalized(row.get(field, '')) for field in ('title', 'excerpt')]
            return all(any(term in field for field in fields) for term in terms)

        rows = [row for row in record['evidence']
                if (not args.status or row['status'] == args.status)
                and (not args.matching_meaning or row.get('meaning_match') is True)
                and matches(row)]
        if args.command == 'chronology':
            return chronology(rows, args.from_date, args.to_date, args.earliest)
        return rows
    if args.command == 'status':
        return dict(run_id=record['run_id'], term=record['term'], meaning=record['meaning'],
                    budget=core.budget_status(record), evidence_count=len(record['evidence']),
                    earliest_candidates=core.earliest_candidates(record), trends=len(record['trends']),
                    conclusion=record['conclusions'][-1] if record['conclusions'] else None)
    if args.command == 'render':
        from report import render
        return dict(report=str(render(record)))
    if args.command == 'resume':
        core.start_session(record)
    elif args.command == 'finish':
        core.finish_session(record, args.reason)
    elif args.command == 'record':
        payload = read_json(args.input)
        items = payload if isinstance(payload, list) else [payload]
        if not items or not all(isinstance(item, dict) for item in items):
            raise ValueError('输入必须为 JSON 对象或非空对象数组')
        changed = copy.deepcopy(record)
        operation = {'evidence': core.add_evidence, 'log': core.add_log, 'conclusion': core.add_conclusion}[args.kind]
        for item in items:
            operation(changed, item)
        record = changed
    elif args.command == 'import-trends':
        from trends import parse_csv
        metadata = read_json(args.metadata)
        if not isinstance(metadata, dict) or metadata.get('term') != record['term']:
            raise ValueError('趋势 term 必须与当前调查词条一致；别称数据应单独建立调查')
        series = parse_csv(Path(args.csv), args.format, metadata)
        series['id'] = 'T%03d' % (len(record['trends']) + 1)
        # Append new files only. Failed concurrent saves cannot overwrite earlier raw data.
        relative = 'trends/' + series['id'] + '-raw.csv'
        target = Path(record['_path']).parent / relative
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            raise ValueError('原始数据目标已存在；请检查此前未完成的导入，禁止覆盖')
        with Path(args.csv).open('rb') as source, target.open('xb') as out:
            shutil.copyfileobj(source, out)
        series.update(raw_file=relative, imported_at=core.now())
        record['trends'].append(series)
        try:
            core.save_run(record)
        except Exception:
            target.unlink()
            raise
        return dict(path=record['_path'], series_id=series['id'], peak=series['peak'])
    core.save_run(record)
    return dict(path=record['_path'], revision=record['revision'], budget=core.budget_status(record))


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    args = parser().parse_args()
    try:
        result = execute(args)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as error:
        print('错误：' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
