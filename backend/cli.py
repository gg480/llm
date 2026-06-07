"""CLI 入口 — 提供 SOP 管理命令

用法:
    python -m backend.cli sop list                     # 列出所有 SOP 实例
    python -m backend.cli sop start <template>          # 启动新 SOP
    python -m backend.cli sop status <sop_id>           # 查看 SOP 状态
    python -m backend.cli sop advance <sop_id> <step>   # 推进步骤
    python -m backend.cli sop block <sop_id> <step> <reason>  # 标记阻塞
"""

import json
import sys

import click

from backend.sop import SOPEngine, SOPDefinition, SOPStep


@click.group()
def cli():
    pass


@cli.group()
def sop():
    """SOP 流程管理"""
    pass


@sop.command("list")
def sop_list():
    """列出所有 SOP 运行实例"""
    engine = SOPEngine()
    items = engine.list()
    if not items:
        click.echo("暂无 SOP 运行实例")
        return
    click.echo(f"共 {len(items)} 个 SOP 实例:")
    for item in items:
        click.echo(f"  {item['sop_id']}  [{item['name']}] 进度: {item['progress']}%")


@sop.command("start")
@click.argument("template_name")
def sop_start(template_name: str):
    """启动一个新的 SOP 流程（从模板加载）"""
    engine = SOPEngine()
    try:
        sop_def = engine.load(template_name)
    except FileNotFoundError as e:
        click.echo(f"错误: {e}", err=True)
        sys.exit(1)

    state = engine.create(sop_def)
    click.echo(f"已启动 SOP: {state.sop_id}")
    status = engine.get_status(state)
    click.echo(f"  名称: {status['name']}")
    click.echo(f"  总步骤: {status['total_steps']}")
    if status["current_step"]:
        click.echo(f"  当前步骤: {status['current_step']['name']}")


@sop.command("status")
@click.argument("sop_id")
def sop_status(sop_id: str):
    """查看 SOP 执行状态"""
    engine = SOPEngine()
    state = engine.load_state(sop_id)
    if state is None:
        click.echo(f"未找到 SOP 实例: {sop_id}", err=True)
        sys.exit(1)
    status = engine.get_status(state)
    click.echo(f"SOP: {status['name']} ({status['sop_id']})")
    click.echo(f"进度: {status['progress_percentage']}% ({status['current_step_index']}/{status['total_steps']})")
    if status["current_step"]:
        click.echo(f"当前步骤: {status['current_step']['name']} ({status['current_step']['id']})")
    click.echo("\n步骤状态:")
    for sid, s in status["step_statuses"].items():
        name = sid
        # 从 definition 找 name
        for step_def in state.definition.steps:
            if step_def.id == sid:
                name = step_def.name
                break
        marker = "✓" if s == "completed" else "◉" if s == "in_progress" else "✗" if s == "blocked" else "○"
        click.echo(f"  {marker} {name} ({s})")

    if status["blocked_items"]:
        click.echo("\n阻塞项:")
        for item in status["blocked_items"]:
            click.echo(f"  ✗ {item['step_id']}: {item['reason']}")


@sop.command("advance")
@click.argument("sop_id")
@click.argument("step_id")
def sop_advance(sop_id: str, step_id: str):
    """推进到下一步"""
    engine = SOPEngine()
    state = engine.load_state(sop_id)
    if state is None:
        click.echo(f"未找到 SOP 实例: {sop_id}", err=True)
        sys.exit(1)

    try:
        state = engine.advance(state, step_id)
    except ValueError as e:
        click.echo(f"错误: {e}", err=True)
        sys.exit(1)

    status = engine.get_status(state)
    click.echo(f"步骤 {step_id} 已完成")
    click.echo(f"当前进度: {status['progress_percentage']}%")
    if status["current_step"]:
        click.echo(f"下一步: {status['current_step']['name']} ({status['current_step']['id']})")


@sop.command("block")
@click.argument("sop_id")
@click.argument("step_id")
@click.argument("reason")
def sop_block(sop_id: str, step_id: str, reason: str):
    """标记步骤为阻塞"""
    engine = SOPEngine()
    state = engine.load_state(sop_id)
    if state is None:
        click.echo(f"未找到 SOP 实例: {sop_id}", err=True)
        sys.exit(1)

    try:
        state = engine.block(state, step_id, reason)
    except ValueError as e:
        click.echo(f"错误: {e}", err=True)
        sys.exit(1)

    click.echo(f"步骤 {step_id} 已标记为阻塞")
    click.echo(f"原因: {reason}")


if __name__ == "__main__":
    cli()
