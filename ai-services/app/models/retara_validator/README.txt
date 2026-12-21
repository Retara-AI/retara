
RETARA MODALITY VALIDATOR V1

Files:
- retara_validator.onnx: ONNX inference model.
- best_model.pth: Original PyTorch checkpoint.
- config.json: Model configuration.

Input:
- RGB image
- Resize to 224x224
- Convert to tensor
- Normalize using ImageNet mean/std

Output:
- Five raw logits in config.json class order.
- Apply softmax to obtain probabilities.
- Eye score = P(fundus) + P(front_eye).
- Reject if eye score < 0.98924190.
- Otherwise select the higher of fundus/front_eye.

Important:
This is a modality classifier, not a disease diagnostic model.
Image-quality validation is a separate pending stage.
The threshold is an experimental candidate, not a clinically
validated confidence threshold.
