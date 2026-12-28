"""MiniLM ONNX, attention-mask mean pooling and unit-length normalization."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import urllib.request
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from extract import joined

FILES = {
    'mini.onnx':('onnx/model_quint8_avx2.onnx','b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21'),
    'tokenizer.json':('tokenizer.json','be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037')
}


@lru_cache(None)
def model():
    for name,(remote,digest) in FILES.items():
        path = Path('data')/name
        if not path.exists():
            urllib.request.urlretrieve('https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/'+remote,path)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Model checksum mismatch: '+name)
    tok = Tokenizer.from_file('data/tokenizer.json')
    tok.enable_truncation(max_length=256)
    tok.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    return tok,ort.InferenceSession('data/mini.onnx',opts,providers=['CPUExecutionProvider'])


def encode(texts):
    tok,session = model()
    tokens = tok.encode_batch(texts)
    inputs = {k:np.array([getattr(t,attr) for t in tokens],dtype=np.int64)
              for k,attr in [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')]}
    hidden = session.run(None,inputs)[0]
    pooled = (hidden*inputs['attention_mask'][:,:,None].astype('float32')).sum(1)
    return pooled/np.linalg.norm(pooled,axis=1,keepdims=True)


if __name__=='__main__':
    docs = list(map(json.loads,Path('data/articles.jsonl').read_text('utf8').splitlines()))
    texts = sorted([(int(d['id']),joined(d)) for d in docs if joined(d)],key=lambda pair:len(pair[1]))
    assert len(texts)==21577
    # Row number is the numeric NEWID. NaN marks absence and never enters Elasticsearch.
    vectors = np.full((21579,384),np.nan,dtype='float32')
    for i in range(0,len(texts),32):
        ids,batch = zip(*texts[i:i+32])
        vectors[list(ids)] = encode(list(batch))
        if i%1024==0:
            print(i,flush=True)
    assert np.isnan(vectors[12793]).all()
    assert np.isclose(np.linalg.norm(vectors,axis=1),1).sum()==21577
    np.save('data/embeddings.npy',vectors)
    print('PASS 21577 normalized vectors')
