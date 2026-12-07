# Descriptions of All DiTallTracker Experiments

## Experiments Overview

1. `quick_control`
   - plain allTracker training experiment
   - DiT model: no CogVideoX-2B
   - training: finetune all allTracker weights
     - 2,000 steps

2. `quick_dit`
   - DiT model: Using CogVideoX-2B (frozen)
   - training: finetune all allTracker weights

3. `lora_8h`
   - DiT model: Using CogVideoX-2B (LoRA fine-tuned - DiTracker-style)
   - training: 
