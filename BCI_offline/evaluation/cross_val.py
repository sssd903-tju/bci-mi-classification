# BCI_offline/evaluation/cross_val.py
import moabb
from moabb.datasets import BNCI2014_001
from moabb.paradigms import LeftRightImagery
from moabb.evaluations import CrossSessionEvaluation
from sklearn.pipeline import make_pipeline
from mne.decoding import CSP
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA

dataset = BNCI2014_001()
dataset.subject_list = [1, 2, 3]  # 指定受试者
paradigm = LeftRightImagery(fmin=8, fmax=30)  # 确保与全局参数一致
pipeline = make_pipeline(CSP(n_components=8), LDA())
evaluation = CrossSessionEvaluation(paradigm=paradigm, datasets=[dataset], n_jobs=-1)
results = evaluation.process({"csp+lda": pipeline})
print(results)