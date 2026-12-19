import json, sys, time, threading, urllib.request
conc, total = int(sys.argv[1]), int(sys.argv[2])
body = json.dumps({"model": "microsoft/Phi-3-mini-4k-instruct", "messages": [{"role": "user", "content": "Explain in about 100 words why GPUs are used for AI."}], "max_tokens": 128}).encode()
lat, toks, lock = [], [0], threading.Lock()
def worker(n):
    for _ in range(n):
        t = time.time()
        r = json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:8000/v1/chat/completions", body, {"Content-Type": "application/json"})))
        with lock: lat.append(time.time() - t); toks[0] += r["usage"]["completion_tokens"]
t0 = time.time(); th = [threading.Thread(target=worker, args=(total // conc,)) for _ in range(conc)]
[x.start() for x in th]; [x.join() for x in th]; dur = time.time() - t0; lat.sort()
print(f"concurrency={conc} requests={len(lat)} seconds={dur:.1f} req_per_s={len(lat)/dur:.2f} output_tokens_per_s={toks[0]/dur:.0f} latency_p50_s={lat[len(lat)//2]:.2f} latency_max_s={lat[-1]:.2f}")
