"""Tabular Q-learning agent for one traffic light."""
import numpy as np


class QLearningAgent:
    def __init__(self, n_states=1024, n_actions=4, alpha=0.1, gamma=0.9, epsilon=1.0, seed=0):
        self.q = np.zeros((n_states, n_actions))
        self.alpha, self.gamma, self.epsilon = alpha, gamma, epsilon
        self.rng = np.random.default_rng(seed)

    def act(self, state, valid_actions, greedy=False):
        """epsilon-greedy choice among the allowed actions."""
        if not greedy and self.rng.random() < self.epsilon:
            return int(self.rng.choice(valid_actions))
        q_values = self.q[state, valid_actions]
        best = np.flatnonzero(q_values == q_values.max())        # break ties randomly
        return int(valid_actions[self.rng.choice(best)])

    def update(self, state, action, reward, next_state, next_valid, done, steps=1.0):
        discount = self.gamma ** steps
        target = reward if done else reward + discount * self.q[next_state, next_valid].max()
        self.q[state, action] += self.alpha * (target - self.q[state, action])
        
    def visited_states(self):
        return int((self.q != 0).any(axis=1).sum())

    def save(self, path):
        np.save(path, self.q)

    def load(self, path):
        self.q = np.load(path)