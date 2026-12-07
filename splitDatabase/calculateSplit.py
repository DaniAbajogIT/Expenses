from splitDatabase.reviewSplitCategories import ReviewSplitCategoriesMixin
from splitDatabase.calculateSplitPreview import CalculateSplitPreviewMixin
from splitDatabase.renderSplit import RenderSplitMixin
from splitDatabase.trackSplitSources import TrackSplitSourcesMixin
class CalculateSplitMixin(ReviewSplitCategoriesMixin, CalculateSplitPreviewMixin, RenderSplitMixin, TrackSplitSourcesMixin):
    def parentMovements(self):
        return [movement for movement in self.availableParentMovements()
                if movement[0] in self.selectedParentIds]















