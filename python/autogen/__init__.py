"""interior-autogen: spec 2D -> model 3D SketchUp + dimensi, BIM/IFC, BOQ/RAB, gambar 2D."""
__version__ = "0.1.0"
from .spec import load_spec, Spec, Rates, SpecError          # noqa: F401
from .boq import compute_report, bim_elements, charges        # noqa: F401
