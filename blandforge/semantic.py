"""Optional local image/text embedding comparison; never downloads weights implicitly."""
from pathlib import Path

def compare(path,description,weights,model_name="ViT-B-32"):
    import torch
    import open_clip
    from PIL import Image
    weights=Path(weights).expanduser().resolve()
    if not weights.is_file(): raise ValueError("local checkpoint required")
    model,_,preprocess=open_clip.create_model_and_transforms(model_name,pretrained=str(weights),device="cpu")
    model.eval()
    tokenize=open_clip.get_tokenizer(model_name)
    with torch.inference_mode():
        with Image.open(path) as source:
            image=preprocess(source.convert("RGB")).unsqueeze(0)
        a=model.encode_image(image); b=model.encode_text(tokenize([description]))
        a=a/a.norm(dim=-1,keepdim=True); b=b/b.norm(dim=-1,keepdim=True)
        cosine=float((a@b.T).item())
    return {"cosine_similarity":cosine,"model":model_name,"note":"Not a calibrated aesthetic or acceptance score."}
