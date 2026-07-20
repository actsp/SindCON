from datetime import date, timedelta
import hmac
import hashlib
import json
import urllib.request
from ..extensions import db
from ..models import AutomationEvent, PreventivePlan, WebhookSubscription, WorkOrder, WorkOrderHistory, User
from ..timezone import local_now

def run_preventive_automation(condominium_id=None):
    stmt=db.select(PreventivePlan).where(PreventivePlan.active.is_(True), PreventivePlan.auto_create_order.is_(True),
        PreventivePlan.next_execution<=date.today()+timedelta(days=7))
    if condominium_id: stmt=stmt.where(PreventivePlan.condominium_id==condominium_id)
    plans=db.session.scalars(stmt).all()
    created=0
    for p in plans:
        exists=db.session.scalar(db.select(WorkOrder).where(
            WorkOrder.condominium_id==p.condominium_id, WorkOrder.asset_id==p.asset_id,
            WorkOrder.title==p.title, WorkOrder.status!="concluida"))
        if exists: continue
        author=db.session.scalar(db.select(User).where(User.condominium_id==p.condominium_id).order_by(User.id))
        if not author or not p.asset.location_id: continue
        order=WorkOrder(condominium_id=p.condominium_id,location_id=p.asset.location_id,asset_id=p.asset_id,
            author_id=author.id,title=p.title,service_type="inspecao",category="preventiva",
            description=p.checklist or "Executar plano preventivo.",priority="media",status="aberta",kanban_column_id="aberta",
            scheduled_date=p.next_execution,due_date=p.next_execution)
        db.session.add(order);db.session.flush()
        db.session.add(WorkOrderHistory(work_order_id=order.id,user_id=author.id,event="Criada por automação",new_value="aberta"))
        db.session.add(AutomationEvent(
            condominium_id=p.condominium_id,
            event_type="work_order.created_by_preventive_plan",
            entity_type="work_order",
            entity_id=order.id,
            payload={"preventive_plan_id": p.id, "asset_id": p.asset_id, "scheduled_date": str(p.next_execution)}
        ))
        p.next_execution=p.next_execution+timedelta(days=p.frequency_days);created+=1
    db.session.commit()
    return created

def dispatch_webhooks(limit=50):
    events = db.session.scalars(
        db.select(AutomationEvent)
        .where(AutomationEvent.status == "pending")
        .order_by(AutomationEvent.created_at)
        .limit(limit)
    ).all()
    delivered = 0
    failed = 0
    for event in events:
        hooks = db.session.scalars(
            db.select(WebhookSubscription).where(
                WebhookSubscription.condominium_id == event.condominium_id,
                WebhookSubscription.active.is_(True),
            )
        ).all()
        matching_hooks = [hook for hook in hooks if "*" in (hook.events or []) or event.event_type in (hook.events or [])]
        if not matching_hooks:
            event.status = "skipped"
            event.processed_at = local_now()
            continue
        payload = json.dumps({
            "id": event.id,
            "event_type": event.event_type,
            "entity_type": event.entity_type,
            "entity_id": event.entity_id,
            "payload": event.payload,
            "created_at": event.created_at.isoformat(),
        }).encode("utf-8")
        ok = True
        for hook in matching_hooks:
            headers = {"Content-Type": "application/json", "User-Agent": "SindCON_ERP-Webhooks/1.0"}
            if hook.secret:
                signature = hmac.new(hook.secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
                headers["X-SindCON-Signature"] = f"sha256={signature}"
            req = urllib.request.Request(hook.target_url, data=payload, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=10) as response:
                    hook.last_status = str(response.status)
                    hook.last_delivery_at = local_now()
                    delivered += 1
            except Exception as exc:
                hook.last_status = f"error:{exc.__class__.__name__}"
                hook.last_delivery_at = local_now()
                ok = False
        event.attempts += 1
        event.status = "processed" if ok else "failed"
        event.processed_at = local_now()
        failed += 0 if ok else 1
    db.session.commit()
    return {"events": len(events), "delivered": delivered, "failed": failed}
