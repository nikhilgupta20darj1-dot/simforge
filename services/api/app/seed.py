"""Reference materials. Typical room-temperature handbook values."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Material

MATERIALS = [
    # name, k [W/mK], alpha [m^2/s], density [kg/m^3], yield [MPa]
    ("steel", 50.0, 1.172e-5, 7850, 250),
    ("stainless_steel", 16.2, 4.2e-6, 8000, 215),
    ("aluminium", 205.0, 9.7e-5, 2700, 95),
    ("copper", 385.0, 1.11e-4, 8960, 70),
]


def seed_materials(db: Session) -> None:
    existing = set(db.scalars(select(Material.name)))
    for name, k, alpha, rho, ys in MATERIALS:
        if name not in existing:
            db.add(Material(name=name, conductivity_w_mk=k, diffusivity_m2_s=alpha,
                            density_kg_m3=rho, yield_strength_mpa=ys))
    db.commit()
