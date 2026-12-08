# ONNX 두 개로 내보내기: vits_front.onnx (글자→길이) / vits_back.onnx (늘린 prior→소리)
import os, torch
from common import HERE, CKPT, load_net, patch_for_export, strip_weight_norm, sdp_reverse

class Front(torch.nn.Module):
    def __init__(s, net): super().__init__(); s.net = net
    def forward(s, x, x_lengths, noise_w, noise_scale_w):
        xx, m_p, logs_p, x_mask = s.net.enc_p(x, x_lengths)
        logw = sdp_reverse(s.net.dp, xx, x_mask, noise_w * noise_scale_w)
        return m_p, logs_p, logw, x_mask

class Back(torch.nn.Module):
    def __init__(s, net): super().__init__(); s.net = net
    def forward(s, m, logs, y_mask, noise, noise_scale):
        z_p = m + noise * torch.exp(logs) * noise_scale
        z = s.net.flow(z_p, y_mask, g=None, reverse=True)
        return s.net.dec(z * y_mask)

if __name__ == '__main__':
    patch_for_export()
    net = load_net(); strip_weight_norm(net)
    T, Fr = 37, 150
    x = torch.randint(1, 70, (1, T)); xl = torch.LongTensor([T])
    nw = torch.randn(1, 2, T); nsw = torch.tensor([0.8])
    kw = dict(opset_version=17, do_constant_folding=True, dynamo=False)
    torch.onnx.export(Front(net), (x, xl, nw, nsw), os.path.join(HERE, 'vits_front.onnx'),
        input_names=['x', 'x_lengths', 'noise_w', 'noise_scale_w'],
        output_names=['m_p', 'logs_p', 'logw', 'x_mask'],
        dynamic_axes={'x': {1: 'T'}, 'noise_w': {2: 'T'}, 'm_p': {2: 'T'}, 'logs_p': {2: 'T'},
                      'logw': {2: 'T'}, 'x_mask': {2: 'T'}}, **kw)
    m = torch.randn(1, 192, Fr); lg = torch.randn(1, 192, Fr) * 0.1 - 1
    ym = torch.ones(1, 1, Fr); nz = torch.randn(1, 192, Fr); ns = torch.tensor([0.667])
    torch.onnx.export(Back(net), (m, lg, ym, nz, ns), os.path.join(HERE, 'vits_back.onnx'),
        input_names=['m', 'logs', 'y_mask', 'noise', 'noise_scale'], output_names=['audio'],
        dynamic_axes={'m': {2: 'F'}, 'logs': {2: 'F'}, 'y_mask': {2: 'F'}, 'noise': {2: 'F'}, 'audio': {2: 'S'}}, **kw)
    print('ckpt', CKPT); print('done')
