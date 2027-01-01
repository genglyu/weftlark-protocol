"""Offline protocol checks and independent example readers."""

# Discovery can start in the protocol checkout or in its parent project.
if "." in __name__:
    from .. import conformance
else:
    import conformance

__all__ = ["conformance"]
