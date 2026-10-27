from scripts.world_memory.iws import model_identity


def test_cache_identity_ignores_load_duration_but_preserves_numerical_inputs():
    metadata=dict(checkpoint_sha256='a',config_sha256='b',effective_algorithm={'n_frames':10},
                  iws_commit='c',precision='float32',torch_version='2.7.1',attention_backend='math',
                  load_seconds=1,gpu='H200')
    original=model_identity(metadata)
    metadata.update(load_seconds=20,gpu='H100')
    assert model_identity(metadata)==original
    metadata['checkpoint_sha256']='different'
    assert model_identity(metadata)!=original
