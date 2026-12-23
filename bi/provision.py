"""Первичная настройка для Apache Superset 4.1.2. Сохраняет правки в UI."""
import json
import os
from urllib.parse import quote_plus

from superset.app import create_app


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def metric(column, label):
    return {
        "expressionType": "SQL", "sqlExpression": f"SUM({column})",
        "label": label, "hasCustomLabel": True, "optionName": f"sum_{column}",
    }


def layout(charts):
    root, grid, header = "ROOT_ID", "GRID_ID", "HEADER_ID"
    pos = {
        "DASHBOARD_VERSION_KEY": "v2",
        root: dict(id=root, type="ROOT", children=[grid]),
        grid: dict(id=grid, type="GRID", parents=[root], children=[]),
        header: dict(id=header, type="HEADER", meta={"text": "Фитнес · обзор активности"}),
    }
    for i, (chart, width, height) in enumerate(zip(charts, [3, 9, 6, 6], [30, 30, 49, 49])):
        row = f"ROW-{i // 2}"
        if row not in pos:
            pos[grid]["children"].append(row)
            pos[row] = dict(id=row, type="ROW", parents=[root, grid], children=[],
                            meta={"background": "BACKGROUND_TRANSPARENT"})
        key = f"CHART-{chart.id}"
        pos[row]["children"].append(key)
        pos[key] = dict(id=key, type="CHART", parents=[root, grid, row], children=[],
                        meta=dict(chartId=chart.id, width=width, height=height,
                                  sliceName=chart.slice_name, uuid=str(chart.uuid)))
    return pos


def provision():
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    session = db.session
    admin = sm.find_user(username="admin")
    if not admin:
        admin = sm.add_user("admin", "Fitness", "Student", "admin@fitness.local",
                            sm.find_role("Admin"), os.environ["SUPERSET_ADMIN_PASSWORD"])
        if not admin:
            raise RuntimeError("Не удалось создать администратора")

    if session.query(Dashboard).filter_by(slug="fitness").first():
        print("Дашборд уже существует. Пользовательские настройки сохранены.")
        return

    database = session.query(Database).filter_by(database_name="Fitness ClickHouse").first()
    if not database:
        database = Database(database_name="Fitness ClickHouse", expose_in_sqllab=True)
        password = quote_plus(os.environ["CH_PASSWORD"])
        database.set_sqlalchemy_uri(f"clickhousedb://tracker:{password}@clickhouse:8123/fitness")
        session.add(database)
        session.flush()

    def dataset(name):
        table = session.query(SqlaTable).filter_by(database_id=database.id, schema="fitness",
                                                   table_name=name).first()
        if not table:
            table = SqlaTable(database=database, schema="fitness", table_name=name, owners=[admin])
            session.add(table)
            session.flush()
        table.fetch_metadata()
        if "user_id" not in {col.column_name for col in table.columns}:
            raise RuntimeError(f"В {name} не найден ключ для фильтра")
        return table

    daily = dataset("daily_user_agg")
    hourly = dataset("hourly_activity_agg")
    facts = dataset("v_fitness_enriched")
    for col in facts.columns:
        if col.column_name == "user_name":
            col.verbose_name = "Пользователь"

    def chart(title, source, kind, **params):
        form = dict(datasource=f"{source.id}__table", viz_type=kind, adhoc_filters=[],
                    time_range="No filter", **params)
        form.setdefault("row_limit", 10000)
        item = Slice(slice_name=title, datasource_id=source.id, datasource_type="table",
                     viz_type=kind, params=encode(form), owners=[admin])
        session.add(item)
        session.flush()
        return item

    distance = metric("distance_km", "Расстояние, км")
    charts = [
        chart("Всего шагов", daily, "big_number_total",
              metric=metric("step_sum", "Шаги"), y_axis_format=",.0f",
              subheader="За всю историю"),
        chart("Шаги по часам · UTC", hourly, "echarts_timeseries_line",
              x_axis="hour", time_grain_sqla="PT1H", metrics=[metric("step_sum", "Шаги")],
              groupby=[], show_legend=False, area=True, opacity=0.15,
              x_axis_time_format="%d.%m %H:%M", y_axis_format=",.0f"),
        chart("Расход энергии по занятиям · ккал", facts, "echarts_timeseries_bar",
              x_axis="activity_name", metrics=[metric("calories", "Ккал")],
              groupby=[], show_legend=False, show_value=True, y_axis_format=",.0f",
              x_axis_label_rotation=30, x_axis_label_interval=0),
        chart("Топ-10 по дистанции", facts, "table", query_mode="aggregate",
              groupby=["user_name"], metrics=[distance], order_by_cols=[],
              order_desc=True, orderby=[[distance, False]], row_limit=10,
              column_config={"Расстояние, км": {"d3NumberFormat": ",.2f", "showCellBars": True}}),
    ]
    user_filter = {
        "id": "NATIVE_FILTER-user", "type": "NATIVE_FILTER", "name": "Пользователь",
        "filterType": "filter_select",
        "targets": [{"datasetId": facts.id, "column": {"name": "user_id"}}],
        "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
        "controlValues": {"enableEmptyFilter": False, "multiSelect": True, "inverseSelection": False},
        "cascadeParentIds": [], "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
        "chartsInScope": [c.id for c in charts], "tabsInScope": [],
    }
    board = Dashboard(dashboard_title="Фитнес · обзор активности", slug="fitness",
                      published=True, owners=[admin], slices=charts, created_by=admin, changed_by=admin,
                      position_json=encode(layout(charts)),
                      json_metadata=encode({"native_filter_configuration": [user_filter],
                                            "color_scheme": "supersetColors", "refresh_frequency": 300,
                                            "timed_refresh_immune_slices": []}))
    session.add(board)
    session.commit()
    print("Готово: 3 датасета, 4 диаграммы и фильтр пользователя.")


if __name__ == "__main__":
    with create_app().app_context():
        provision()
