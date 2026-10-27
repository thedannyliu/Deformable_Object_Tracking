"""Observation prediction scores; physical-state metrics use separate protocols."""
import cv2
import numpy as np


def observation_metrics(predicted_rgb, reference_rgb):
    predicted = np.asarray(predicted_rgb, dtype=np.float64)
    reference = np.asarray(reference_rgb, dtype=np.float64)/255
    if predicted.shape != reference.shape or not np.isfinite(predicted).all():
        raise ValueError('Missing or invalid RGB predictions')
    per_frame = ((predicted-reference)**2).mean(axis=(1,2,3))
    return {'protocol': 'iws-observation-replay-v1', 'mse': float(per_frame.mean()),
            'psnr_mean_db': float(np.mean(-10*np.log10(np.maximum(per_frame,1e-12)))),
            'frame_count': len(predicted), 'coverage': 1.0,
            'scope': 'RGB agreement; not physical/material-state accuracy',
            'per_frame_mse': per_frame.tolist()}


def comparison_video(path, rgb, reference, frame_ids, fps=10):
    height,width = rgb.shape[1:3]
    writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(width*2,height))
    if not writer.isOpened():
        raise RuntimeError('Video encoder unavailable')
    for prediction, actual, frame in zip(rgb, reference, frame_ids):
        pane=np.concatenate([actual,np.clip(prediction*255,0,255).astype(np.uint8)],axis=1)
        cv2.putText(pane,f'source {frame}: reference | predicted',(3,12),cv2.FONT_HERSHEY_SIMPLEX,.3,(255,255,255),1)
        writer.write(cv2.cvtColor(pane,cv2.COLOR_RGB2BGR))
    writer.release()
