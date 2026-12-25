"""One strict JSON-boolean validator, shared by every approval route.

Pydantic's plain ``bool`` coerces text: "yes" becomes True and "no" becomes False.
For an approval that is a deny becoming an allow, so both routers refuse anything
that is not literally true or false and answer 422.
"""


def strict_bool(value: object) -> bool:
    """A real JSON boolean: anything else is refused, not coerced.

    Pydantic's plain ``bool`` turns the string "yes" into True, so a client that
    sends text can turn a deny into an allow. The route then answers 422.
    """
    if isinstance(value, bool):
        return value
    raise ValueError("expected a JSON boolean (true or false)")


