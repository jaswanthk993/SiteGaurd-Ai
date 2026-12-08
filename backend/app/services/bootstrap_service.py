from typing import Dict, List
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.auth import Permission, Role, RolePermission, User
from app.models.sites import SafetyRuleConfiguration


ROLE_DEFINITIONS: Dict[str, Dict[str, object]] = {
    "Administrator": {
        "description": "Full platform administration, RBAC management, safety rules, and operational oversight.",
        "permissions": [
            "user:read", "user:write", "role:manage",
            "site:read", "site:write", "rule:write",
            "inspection:read", "inspection:write", "inspection:submit",
            "evidence:read", "evidence:write",
            "hazard:read", "hazard:write", "hazard:review",
            "action:read", "action:propose", "action:assign", "action:execute", "action:close",
            "agent:read", "agent:retry", "report:generate", "audit:read",
        ],
    },
    "Safety Manager": {
        "description": "Manages sites, safety rules, confirms findings, assigns corrective actions, and approves final closures.",
        "permissions": [
            "user:read",
            "site:read", "site:write", "rule:write",
            "inspection:read", "inspection:write", "inspection:submit",
            "evidence:read", "evidence:write",
            "hazard:read", "hazard:write", "hazard:review",
            "action:read", "action:propose", "action:assign", "action:close",
            "agent:read", "agent:retry", "report:generate", "audit:read",
        ],
    },
    "Site Inspector": {
        "description": "Conducts site inspections, uploads photographic/document evidence, and logs hazard observations.",
        "permissions": [
            "site:read",
            "inspection:read", "inspection:write", "inspection:submit",
            "evidence:read", "evidence:write",
            "hazard:read", "hazard:write",
            "action:read",
            "agent:read", "report:generate",
        ],
    },
    "Reviewer": {
        "description": "Reviews AI-flagged and inspector-reported hazards and evaluates verification records.",
        "permissions": [
            "site:read",
            "inspection:read",
            "evidence:read",
            "hazard:read", "hazard:review",
            "action:read", "action:propose",
            "agent:read", "report:generate", "audit:read",
        ],
    },
    "Supervisor": {
        "description": "Receives assigned corrective actions, updates remediation progress, and submits corrective evidence.",
        "permissions": [
            "site:read",
            "inspection:read",
            "evidence:read", "evidence:write",
            "hazard:read",
            "action:read", "action:execute",
            "agent:read",
        ],
    },
}

DEFAULT_INSPECTION_CATEGORIES: List[str] = [
    "PPE Compliance",
    "Working at Height",
    "Scaffolding",
    "Electrical Safety",
    "Fire Safety",
    "Housekeeping",
    "Equipment Safety",
    "Manual Handling",
    "General Site Inspection",
]

DEFAULT_RISK_MATRIX: Dict[str, object] = {
    "formula": "final_score = round(likelihood * consequence * exposure * existing_controls_factor, 2)",
    "likelihood_scale": {"1": "Rare", "2": "Unlikely", "3": "Possible", "4": "Likely", "5": "Almost Certain"},
    "consequence_scale": {"1": "Negligible", "2": "Minor", "3": "Moderate", "4": "Major", "5": "Catastrophic"},
    "exposure_modifiers": {"0.5": "Infrequent", "1.0": "Occasional", "1.5": "Frequent", "2.0": "Continuous"},
    "controls_modifiers": {"0.5": "Strong Engineering Controls", "0.75": "Partial Administrative Controls", "1.0": "No Effective Controls"},
    "severity_thresholds": {
        "low": {"max": 5.0, "sla_hours": 168},
        "moderate": {"max": 11.99, "sla_hours": 72},
        "high": {"max": 19.99, "sla_hours": 24},
        "critical": {"min": 20.0, "sla_hours": 4},
    },
}


def bootstrap_rbac_and_defaults(db: Session) -> None:
    """Idempotently ensure roles, permissions, default safety rule config, and core demo accounts exist."""
    all_perm_codes = sorted({p for cfg in ROLE_DEFINITIONS.values() for p in cfg["permissions"]})
    perm_map: Dict[str, Permission] = {}
    for code in all_perm_codes:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if not perm:
            perm = Permission(code=code, description=f"Permission to {code.replace(':', ' ')}")
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    role_map: Dict[str, Role] = {}
    for role_name, cfg in ROLE_DEFINITIONS.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name, description=str(cfg["description"]))
            db.add(role)
            db.flush()
        existing_perm_ids = {rp.permission_id for rp in role.role_permissions}
        for code in cfg["permissions"]:
            p = perm_map[code]
            if p.id not in existing_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=p.id))
        role_map[role_name] = role
    db.flush()

    settings = get_settings()
    if settings.env.lower() != "production" or settings.seed_demo_users:
        default_users = [
            ("admin@siteguard.ai", "Amina Al Mansoori", "Administrator", "Platform Administrator", "SiteGuard123!"),
            ("manager@siteguard.ai", "Tariq Al Hashimi", "Safety Manager", "HSE Safety Manager", "SiteGuard123!"),
            ("inspector@siteguard.ai", "Rami Haddad", "Site Inspector", "Senior Site Inspector", "SiteGuard123!"),
            ("reviewer@siteguard.ai", "Nadia Kareem", "Reviewer", "Safety Compliance Reviewer", "SiteGuard123!"),
            ("supervisor@siteguard.ai", "Khalid Darwish", "Supervisor", "Zone B Site Supervisor", "SiteGuard123!"),
        ]
        for email, full_name, role_name, job_title, pwd in default_users:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                db.add(
                    User(
                        email=email,
                        full_name=full_name,
                        password_hash=hash_password(pwd),
                        role_id=role_map[role_name].id,
                        job_title=job_title,
                        preferred_language="en",
                        is_active=True,
                    )
                )
    elif settings.admin_email and settings.admin_password:
        admin_email = settings.admin_email.lower().strip()
        if not db.query(User).filter(User.email == admin_email).first():
            db.add(
                User(
                    email=admin_email,
                    full_name="Platform Administrator",
                    password_hash=hash_password(settings.admin_password),
                    role_id=role_map["Administrator"].id,
                    job_title="Administrator",
                    preferred_language="en",
                    is_active=True,
                )
            )

    global_rule = (
        db.query(SafetyRuleConfiguration)
        .filter(SafetyRuleConfiguration.site_id.is_(None), SafetyRuleConfiguration.is_active.is_(True))
        .first()
    )
    if not global_rule:
        db.add(
            SafetyRuleConfiguration(
                site_id=None,
                name="Default SiteGuard Demonstration Risk Matrix",
                version="1.0.0",
                is_active=True,
                risk_matrix_json=DEFAULT_RISK_MATRIX,
                inspection_categories_json=DEFAULT_INSPECTION_CATEGORIES,
            )
        )
    db.commit()
