from expenseApplication.manageExpensePeriodRange import ManageExpensePeriodRangeMixin
from expenseApplication.selectExpenseMovements import SelectExpenseMovementsMixin
from expenseApplication.manageExpenseMovementActions import ManageExpenseMovementActionsMixin
class ManageExpensePeriodMixin(ManageExpensePeriodRangeMixin, SelectExpenseMovementsMixin, ManageExpenseMovementActionsMixin):






    def refresh(self):
        return refreshApplicationAction(self)

    def updateExpenseCategories(self, reportedMovements=None):
        return updateExpenseCategoriesAction(self, reportedMovements)














    def updateMonthlyDetail(self):
        return updateMonthlyDetailAction(self)

    def updateMovementTotal(self):
        return updateMovementTotalAction(self)

    def updateSummary(self):
        return updateSummaryAction(self)












