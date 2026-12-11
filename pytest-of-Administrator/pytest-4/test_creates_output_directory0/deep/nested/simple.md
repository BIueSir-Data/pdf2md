# **A Direct Approach to Set Prediction**

## **1 Introduction**

Object detection models usually predict boxes indirectly, defining surrogate regression problems over proposals and anchors. This paper removes those proxies and predicts the final set directly.

## **2 Method**

The first paragraph explains the problem setting and why the usual pipeline is indirect. Modern detectors depend on post-processing to collapse near-duplicate predictions. The second paragraph introduces the matching loss. A bipartite matching assigns each prediction to a distinct ground-truth object, which makes the loss permutation invariant. The third paragraph reports results on a standard benchmark. The model is competitive on large objects and weaker on small ones. The fourth paragraph discusses training stability. Longer schedules and auxiliary decoding losses turn out to be necessary.

The first paragraph explains the problem setting and why the usual pipeline is indirect. Modern detectors depend on post-processing to collapse near-duplicate predictions. The second paragraph introduces the matching loss. A bipartite matching assigns each prediction to a distinct ground-truth object, which makes the loss permutation invariant. The third paragraph reports results on a standard benchmark. The model is competitive on large objects and weaker on small ones. The fourth paragraph discusses training stability. Longer schedules and auxiliary decoding losses turn out to be necessary.