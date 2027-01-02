"""Shared path constants for the tui test suite (post-restructure).

packages.craft now holds the library (src/), demos and tests; the showcase
app lives in safec/examples/tui and consumes packages.craft as a path
dependency. Tests need both roots. SAFEC can be overridden via the
environment.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
_PROJECTS = os.path.dirname(PKG)
SAFEC = os.environ.get("SAFEC", os.path.join(os.path.dirname(_PROJECTS), "safec"))
CRAFT = os.path.join(SAFEC, "compiler", "build", "craft")
DEMO = os.path.join(PKG, "demo.craft")
SHOWCASE = os.path.join(SAFEC, "examples", "tui", "showcase.craft")
DEMOS = os.path.join(PKG, "demos")
TESTS = HERE
