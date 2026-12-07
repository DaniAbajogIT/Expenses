from formatAmount import formatAmount


def buildTicketItemRow(
        item, ticketName, projectName, materialName=""):
    return (
        ticketName, item.concept, item.units,
        item.supplier, item.magnitude,
        formatAmount(item.unitPriceCents),
        formatAmount(item.totalCents()),
        projectName, materialName)
