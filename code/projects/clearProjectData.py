def clearProjectData(connection):
    counts = {
        table: connection.execute(
            f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in (
            "projects", "project_materials", "products", "tickets",
            "movement_items", "suppliers")}
    with connection:
        connection.execute("DELETE FROM project_material_movements")
        connection.execute("DELETE FROM project_movements")
        connection.execute("DELETE FROM movement_items")
        connection.execute("DELETE FROM tickets")
        connection.execute("DELETE FROM project_materials")
        connection.execute("DELETE FROM projects")
        connection.execute("DELETE FROM products")
        connection.execute("DELETE FROM suppliers")
    return counts
