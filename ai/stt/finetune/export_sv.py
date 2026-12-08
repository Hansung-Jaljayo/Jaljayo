# 미세조정한 SenseVoiceSmall을 보드(sherpa-onnx)와 같은 형식의 onnx(int8)로 내보낸다. 쓰는 법: export_sv.py [state_dict.pt] outdir
# sherpa-onnx scripts/sense-voice/export-onnx.py와 같은 입출력·메타데이터. 모델 코드는 FunASR 내장본을 쓴다
import os, sys, torch, onnx
from funasr import AutoModel
from onnxruntime.quantization import QuantType, quantize_dynamic

def add_meta(fn, meta):
    m = onnx.load(fn)
    while len(m.metadata_props): m.metadata_props.pop()
    for k, v in meta.items():
        p = m.metadata_props.add(); p.key = k; p.value = str(v)
    onnx.save(m, fn)

def fwd(self, x, x_length, language, text_norm):
    lq = self.embed(language).unsqueeze(1); tq = self.embed(text_norm).unsqueeze(1)
    eq = self.embed(torch.LongTensor([[1, 2]])).repeat(x.size(0), 1, 1)
    x = torch.cat((lq, eq, tq, x), dim=1); x_length = x_length + 4
    eo, el = self.encoder(x, x_length)
    if isinstance(eo, tuple): eo = eo[0]
    return self.ctc.ctc_lo(eo)

def cmvn(fn):
    nm = inv = None
    for line in open(fn):
        if not line.startswith('<LearnRateCoef>'): continue
        t = line.split()[3:-1]
        if nm is None: nm = ','.join(t)
        else: inv = ','.join(t)
    return nm, inv

@torch.no_grad()
def main():
    ck = sys.argv[1] if len(sys.argv) > 2 else None; od = sys.argv[-1]; os.makedirs(od, exist_ok=True)
    am = AutoModel(model="FunAudioLLM/SenseVoiceSmall", hub="hf", device="cpu", disable_update=True)
    model = am.model; kw = am.kwargs
    if ck: print(model.load_state_dict(torch.load(ck, map_location='cpu')))
    model.eval(); model.__class__.forward = fwd
    x = torch.randn(2, 100, 560); xl = torch.tensor([80, 100], dtype=torch.int32)
    fn = f'{od}/model.onnx'
    torch.onnx.export(model, (x, xl, torch.tensor([0, 3], dtype=torch.int32), torch.tensor([14, 15], dtype=torch.int32)), fn,
        opset_version=13, input_names=['x', 'x_length', 'language', 'text_norm'], output_names=['logits'],
        dynamic_axes={'x': {0: 'N', 1: 'T'}, 'x_length': {0: 'N'}, 'language': {0: 'N'}, 'text_norm': {0: 'N'}, 'logits': {0: 'N', 1: 'T'}}, dynamo=False)
    fc = kw['frontend_conf']; nm, inv = cmvn(fc['cmvn_file'])
    add_meta(fn, {'lfr_window_size': fc['lfr_m'], 'lfr_window_shift': fc['lfr_n'], 'normalize_samples': 0, 'neg_mean': nm, 'inv_stddev': inv,
        'model_type': 'sense_voice_ctc', 'version': '2', 'model_author': 'iic', 'maintainer': 'k2-fsa', 'vocab_size': kw['tokenizer'].sp.vocab_size(),
        'comment': 'iic/SenseVoiceSmall' + (' finetuned' if ck else ''), 'lang_auto': model.lid_dict['auto'], 'lang_zh': model.lid_dict['zh'],
        'lang_en': model.lid_dict['en'], 'lang_yue': model.lid_dict['yue'], 'lang_ja': model.lid_dict['ja'], 'lang_ko': model.lid_dict['ko'],
        'lang_nospeech': model.lid_dict['nospeech'], 'with_itn': model.textnorm_dict['withitn'], 'without_itn': model.textnorm_dict['woitn'],
        'url': 'https://huggingface.co/FunAudioLLM/SenseVoiceSmall'})
    quantize_dynamic(model_input=fn, model_output=f'{od}/model.int8.onnx', op_types_to_quantize=['MatMul'], weight_type=QuantType.QUInt8)
    sp = kw['tokenizer'].sp
    with open(f'{od}/tokens.txt', 'w', encoding='utf-8') as f:
        for i in range(sp.vocab_size()): f.write(f'{sp.id_to_piece(i)} {i}\n')
main()
