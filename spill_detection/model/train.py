# build a small in-memory dataset (fine for a prototype-scale dataset)
    images, masks = [], []
    for img_path, mask_path in pairs:
        img = load_image(img_path)
        binary_mask = (load_image(mask_path) > 0.5).astype("float32")
        images.append(img)
        masks.append(binary_mask)
        # augment -> 3x more training samples per pair
        for _ in range(3):
            a_img, a_msk = augment_pair(img, binary_mask)
            images.append(a_img)
            masks.append((a_msk > 0.5).astype("float32"))

    from ..preprocessing.preprocess import to_model_input

    # (samples, 1, H, W) tensors for the model
    X = torch.stack(
        [torch.from_numpy(to_model_input(i).squeeze(0)) for i in images]
    )
    Y = torch.stack(
        [torch.from_numpy(m[np.newaxis, :, :]) for m in masks]
    )