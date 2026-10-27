from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.natural_codec_validation import mask_scores


def test_absent_target_is_not_perfect_and_missing_valid_prediction_fails():
    target=np.zeros((3,4,4),bool);estimate=np.zeros_like(target)
    target[1]=True;estimate[2,0,0]=True
    score=mask_scores(target,estimate,4)
    assert score['iou']==[None,0.,0.]
    assert score['eligible']==[False,True,False] and score['mean_iou']==0.
    assert score['absent_false_positive_pixels']==.5
