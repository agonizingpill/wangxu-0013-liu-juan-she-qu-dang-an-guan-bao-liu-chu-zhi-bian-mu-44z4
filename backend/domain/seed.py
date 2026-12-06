"""Install the North Quay Archive's demonstration series and verified catalog extracts."""
EXAMPLES = {
    "short": (
        "活动预约 回执 报名签到 名额确认",
        "活动预约 志愿者报名 排班 回执",
        "报名签到 场地申请 活动预约 回执",
        "活动预约 更改场次 报名签到 回执",
        "活动预约 短期名册 报名签到 场地申请",
        "活动预约 社区课堂 报名签到 回执",
    ),
    "extended": (
        "设备维保 工程验收 保养协议 合同履约",
        "设备维保 电梯巡检 工程验收 合同履约",
        "设备维保 采购领用 工程验收 保养协议",
        "设备维保 配电交接 工程验收 合同履约",
        "设备维保 质检报告 工程验收 保养协议",
        "设备维保 返修追踪 工程验收 合同履约",
    ),
    "permanent": (
        "创馆章程 建馆决议 捐赠名录 原始档案",
        "创馆章程 街区口述 原始档案 捐赠名录",
        "创馆章程 建馆决议 历年馆志 原始档案",
        "创馆章程 建馆决议 捐赠名录 理事名册",
        "创馆章程 落成纪实 捐赠名录 原始档案",
        "创馆章程 街区沿革 建馆决议 原始档案",
    ),
}


def seed(conn):
    conn.execute(
        "INSERT INTO record_series (code,title,custodian) VALUES "
        "('NQ-EVENT','北埠社区活动场次','活动秘书组'),"
        "('NQ-FOUND','北埠档案馆建馆沿革','理事秘书处') ON CONFLICT DO NOTHING"
    )
    conn.execute(
        "INSERT INTO archive_boxes (accession,series_code,description,closed_on,seal,shelf) VALUES "
        "('NQ-EVENT-A','NQ-EVENT','活动预约 报名签到 名额确认 回执','2018-03-08','NQ-SEAL-A','西库一层 A-11'),"
        "('NQ-EVENT-B','NQ-EVENT','活动预约 场地申请 志愿者报名 回执','2019-07-18','NQ-SEAL-B','西库一层 A-12'),"
        "('NQ-FOUND-A','NQ-FOUND','创馆章程 建馆决议 捐赠名录 原始档案','2016-03-01','NQ-SEAL-F','东库二层 C-04') "
        "ON CONFLICT DO NOTHING"
    )
    with conn.cursor() as cursor:
        for category, documents in EXAMPLES.items():
            cursor.executemany(
                "INSERT INTO retention_examples (sample_no,description,category,source_ref,verified_by) "
                "VALUES (%s,%s,%s,%s,'admin') ON CONFLICT DO NOTHING",
                [(f"NQ-{category.upper()}-{i:02d}", description, category, f"NQ-HISTORY-{i:02d}")
                 for i, description in enumerate(documents, 1)],
            )
