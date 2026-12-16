import torch
from torch import nn

ACTIVATIONS = {"relu": nn.ReLU, "tanh": nn.Tanh, "elu": nn.ELU, "gelu": nn.GELU}


def _mlp(n_in, hidden_layers, neurons, activation, dropout):
    layers, d = [], n_in
    for _ in range(int(hidden_layers)):
        layers += [nn.Linear(d, int(neurons)), ACTIVATIONS[activation](), nn.Dropout(float(dropout))]
        d = int(neurons)
    layers.append(nn.Linear(d, 1))
    return nn.Sequential(*layers)


class MLPNet(nn.Module):
    def __init__(self, n_static, hp):
        super().__init__()
        self.net = _mlp(n_static, hp["hidden_layers"], hp["neurons"], hp["activation"], hp["dropout"])

    def forward(self, x, seq=None):
        return self.net(x)


class GRUNet(nn.Module):
    """GRU nad sekvencom prethodnih nedelja + MLP glava nad [statički feature-i, GRU stanje]."""
    def __init__(self, n_static, hp, seq_in=3):
        super().__init__()
        gh = int(hp.get("gru_hidden", 32))
        self.gru = nn.GRU(seq_in, gh, batch_first=True)
        self.head = _mlp(n_static + gh, hp["hidden_layers"], hp["neurons"], hp["activation"], hp["dropout"])

    def forward(self, x, seq):
        _, h = self.gru(seq)
        return self.head(torch.cat([x, h[-1]], dim=1))


def build_model(n_static, hp):
    return GRUNet(n_static, hp) if hp.get("model_type", "mlp") == "gru" else MLPNet(n_static, hp)