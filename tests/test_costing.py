from app.costing import group_key


def _row(translucent):
    return {"brand_id": 1, "model": "PLA Basic", "material_id": 1, "diameter_mm": 1.75,
            "color_name": "Rouge", "translucent": translucent}


def test_group_key_translucent():
    assert group_key(_row(0), True) != group_key(_row(1), True)
    assert group_key(_row(0), False) == group_key(_row(1), False)
