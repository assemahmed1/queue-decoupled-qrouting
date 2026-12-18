#!/usr/bin/env python3
"""
Generate a 6-page formal academic Research Proposal PDF matching the student template:
"How Adaptive Is Distributed Q-Routing? A Comparative Study of Reinforcement Learning
 Against Shortest-Path and Dynamic Baselines"

Matches the exact structure, font hierarchy, headers, footers, and section distribution
of the provided reference proposal.
"""

import os
os.environ["MPLCONFIGDIR"] = "/tmp/mplconfig"
os.makedirs("/tmp/mplconfig", exist_ok=True)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

PDF_FILENAME = "Research_Proposal_Adaptive_Q_Routing.pdf"

class ProposalDoc:
    def __init__(self, filename=PDF_FILENAME):
        self.filename = filename
        self.pdf = PdfPages(filename)
        self.fig = None
        self.ax = None
        self.renderer = None
        self.current_page = 0
        self.total_pages = 6
        
        # Dimensions in inches (Letter: 8.5 x 11.0)
        self.page_w = 8.5
        self.page_h = 11.0
        self.x_left = 0.90
        self.x_right = 7.60
        self.content_w = self.x_right - self.x_left  # 6.70 inches
        
        # Cursor
        self.y = 10.15

    def new_page(self):
        if self.fig is not None:
            self._draw_header_footer()
            print(f"Page {self.current_page}: ending y = {self.y:.2f} in (safe margin >= 0.75 in)")
            self.pdf.savefig(self.fig, dpi=300)
            plt.close(self.fig)
        
        self.current_page += 1
        self.fig, self.ax = plt.subplots(figsize=(self.page_w, self.page_h))
        self.ax.set_xlim(0, self.page_w)
        self.ax.set_ylim(0, self.page_h)
        self.ax.axis("off")
        self.fig.canvas.draw()
        self.renderer = self.fig.canvas.get_renderer()
        self.y = 10.12

    def _draw_header_footer(self):
        # Running Header (top left)
        hdr_text = "Research Proposal 2: Adaptive Network Routing Optimization via Distributed Q-Learning"
        self.ax.text(self.x_left, 10.45, hdr_text, fontsize=8.0, fontfamily="sans-serif",
                     color="#555555", va="top")
        
        # Running Footer (clean separation)
        ftr_left = "Research Proposal: Adaptive Network Routing Optimization"
        ftr_right = f"Page {self.current_page} of {self.total_pages}"
        
        self.ax.plot([self.x_left, self.x_right], [0.65, 0.65], color="#d0d0d0", lw=0.5)
        self.ax.text(self.x_left, 0.50, ftr_left, fontsize=8.0, fontfamily="sans-serif",
                     color="#666666", va="top")
        self.ax.text(self.x_right, 0.50, ftr_right, fontsize=8.0, fontfamily="sans-serif",
                     color="#666666", va="top", ha="right")

    def measure_w(self, text, fontsize=9.2, fontweight="normal", fontfamily="serif"):
        if not text:
            return 0.0
        t = self.ax.text(0, 0, text, fontsize=fontsize, fontweight=fontweight,
                         fontfamily=fontfamily, alpha=0)
        bbox = t.get_window_extent(self.renderer)
        inv = self.ax.transData.inverted()
        bbox_d = inv.transform([[bbox.x0, bbox.y0], [bbox.x1, bbox.y1]])
        t.remove()
        return bbox_d[1, 0] - bbox_d[0, 0]

    def wrap_text_width(self, text, max_w, fontsize=9.2, fontweight="normal", fontfamily="serif"):
        words = text.split()
        if not words:
            return []
        lines = []
        cur_line = []
        for w in words:
            trial = " ".join(cur_line + [w])
            if self.measure_w(trial, fontsize=fontsize, fontweight=fontweight, fontfamily=fontfamily) <= max_w:
                cur_line.append(w)
            else:
                if cur_line:
                    lines.append(" ".join(cur_line))
                    cur_line = [w]
                else:
                    lines.append(w)
                    cur_line = []
        if cur_line:
            lines.append(" ".join(cur_line))
        return lines

    def wrap_with_first_line_offset(self, text, first_w, normal_w, fontsize=9.2, fontfamily="serif"):
        words = text.split()
        if not words:
            return []
        lines = []
        cur_line = []
        cur_limit = first_w
        for w in words:
            trial = " ".join(cur_line + [w])
            if self.measure_w(trial, fontsize=fontsize, fontfamily=fontfamily) <= cur_limit:
                cur_line.append(w)
            else:
                if cur_line:
                    lines.append(" ".join(cur_line))
                    cur_line = [w]
                    cur_limit = normal_w
                else:
                    lines.append(w)
                    cur_line = []
                    cur_limit = normal_w
        if cur_line:
            lines.append(" ".join(cur_line))
        return lines

    def draw_title(self, lines):
        self.y -= 0.05
        for line in lines:
            self.ax.text(self.x_left, self.y, line, fontsize=18.0, fontweight="bold",
                         fontfamily="serif", color="#111111", va="top")
            self.y -= 0.35
        self.y -= 0.06

    def draw_meta(self, text):
        self.ax.text(self.x_left, self.y, text, fontsize=8.8, fontstyle="italic",
                     fontfamily="serif", color="#2b2b2b", va="top")
        self.y -= 0.26

    def draw_section_heading(self, line1, line2=None):
        self.y -= 0.10
        self.ax.text(self.x_left, self.y, line1, fontsize=11.8, fontweight="bold",
                     fontfamily="serif", color="#111111", va="top")
        if line2:
            self.y -= 0.20
            self.ax.text(self.x_left, self.y, line2, fontsize=11.0, fontweight="bold",
                         fontfamily="serif", color="#111111", va="top")
        self.y -= 0.20

    def draw_subheading(self, text):
        self.y -= 0.04
        self.ax.text(self.x_left, self.y, text, fontsize=9.8, fontweight="bold",
                     fontfamily="serif", color="#1a1a1a", va="top")
        self.y -= 0.16

    def draw_paragraph(self, text, fontsize=9.2, line_spacing=0.170, bottom_margin=0.08):
        lines = self.wrap_text_width(text, self.content_w, fontsize=fontsize)
        for line in lines:
            self.ax.text(self.x_left, self.y, line, fontsize=fontsize, fontfamily="serif",
                         color="#222222", va="top")
            self.y -= line_spacing
        self.y -= bottom_margin

    def draw_bullet(self, bold_prefix, text, fontsize=9.2, line_spacing=0.168, bottom_margin=0.05):
        bullet_x = self.x_left
        text_x = self.x_left + 0.22  # clean separation from bullet
        avail_w = self.x_right - text_x
        
        self.ax.text(bullet_x, self.y, "•", fontsize=9.5, fontfamily="serif",
                     color="#111111", va="top")
        
        if bold_prefix:
            prefix_str = bold_prefix + " "
            prefix_w = self.measure_w(prefix_str, fontsize=fontsize, fontweight="bold")
            first_w = max(0.5, avail_w - prefix_w)
            
            lines = self.wrap_with_first_line_offset(text, first_w, avail_w, fontsize=fontsize)
            
            self.ax.text(text_x, self.y, prefix_str, fontsize=fontsize, fontweight="bold",
                         fontfamily="serif", color="#111111", va="top")
            if lines:
                self.ax.text(text_x + prefix_w, self.y, lines[0], fontsize=fontsize,
                             fontfamily="serif", color="#222222", va="top")
                self.y -= line_spacing
                for line in lines[1:]:
                    self.ax.text(text_x, self.y, line, fontsize=fontsize, fontfamily="serif",
                                 color="#222222", va="top")
                    self.y -= line_spacing
            else:
                self.y -= line_spacing
        else:
            lines = self.wrap_text_width(text, avail_w, fontsize=fontsize)
            for line in lines:
                self.ax.text(text_x, self.y, line, fontsize=fontsize, fontfamily="serif",
                             color="#222222", va="top")
                self.y -= line_spacing
        
        self.y -= bottom_margin

    def draw_numbered_item(self, num_str, text, fontsize=9.2, line_spacing=0.168, bottom_margin=0.05):
        num_x = self.x_left
        text_x = self.x_left + 0.22
        avail_w = self.x_right - text_x
        
        self.ax.text(num_x, self.y, num_str, fontsize=fontsize, fontfamily="serif",
                     color="#111111", va="top")
        
        lines = self.wrap_text_width(text, avail_w, fontsize=fontsize)
        for line in lines:
            self.ax.text(text_x, self.y, line, fontsize=fontsize, fontfamily="serif",
                         color="#222222", va="top")
            self.y -= line_spacing
        self.y -= bottom_margin

    def draw_reference(self, num_str, text, fontsize=9.0, line_spacing=0.165, bottom_margin=0.06):
        num_x = self.x_left
        text_x = self.x_left + 0.26
        avail_w = self.x_right - text_x
        
        self.ax.text(num_x, self.y, num_str, fontsize=fontsize, fontweight="bold",
                     fontfamily="serif", color="#111111", va="top")
        
        lines = self.wrap_text_width(text, avail_w, fontsize=fontsize)
        for line in lines:
            self.ax.text(text_x, self.y, line, fontsize=fontsize, fontfamily="serif",
                         color="#222222", va="top")
            self.y -= line_spacing
        self.y -= bottom_margin

    def close(self):
        if self.fig is not None:
            self._draw_header_footer()
            print(f"Page {self.current_page}: ending y = {self.y:.2f} in (safe margin >= 0.75 in)")
            self.pdf.savefig(self.fig, dpi=300)
            plt.close(self.fig)
        self.pdf.close()
        print(f"✓ Saved {self.total_pages}-page proposal to {self.filename}")


def build_proposal():
    doc = ProposalDoc(PDF_FILENAME)

    # =========================================================================
    # PAGE 1
    # =========================================================================
    doc.new_page()
    doc.draw_title([
        "How Adaptive Is Distributed Q-Routing?",
        "A Comparative Study of Reinforcement",
        "Learning Against Shortest-Path and",
        "Dynamic Routing Baselines"
    ])
    doc.draw_meta("Research proposal for Research Methods in Network | Student name: ________ | Status: Draft, pending approval")

    doc.draw_section_heading("1. Overview")
    doc.draw_paragraph(
        "Communication networks frequently experience bursty traffic and sudden link failures that degrade quality of service. "
        "Standard shortest-path routing protocols (e.g., Dijkstra and ECMP) compute paths based on static metrics and fail to adapt "
        "to transient congestion, resulting in buffer overflows and packet drops. This project asks a harder question: can distributed "
        "tabular Q-Learning (Q-Routing) enable autonomous routers to discover delay-minimizing paths online and adapt to link failures "
        "without centralized coordination? We compare Q-Routing and four algorithmic variants against static Dijkstra, ECMP, and "
        "damped dynamic Dijkstra across benchmark topologies, testing whether reinforcement learning improves delay and loss without "
        "excessive overhead."
    )
    doc.draw_paragraph(
        "All experiments are run offline in a discrete-event simulator (SimPy). No traffic is injected into any live or operational network."
    )

    doc.draw_section_heading("2. Problem Statement")
    doc.draw_paragraph(
        "Production IP networks (OSPF, IS-IS) forward traffic along shortest paths computed from static metrics like propagation "
        "delay or inverse bandwidth. Under asymmetric or bursty loads, these paths become congested bottlenecks while parallel links "
        "remain underutilized. Dynamic link-state routing attempts to update metrics based on observed queues; however, periodic global "
        "recomputation frequently triggers severe route oscillations ('route flapping'), where traffic stampedes back and forth between "
        "paths, causing jitter and throughput collapse. Distributed Q-Routing embeds a local reinforcement learning agent at each router "
        "that updates estimated delivery times asynchronously via local echo feedback from neighbors. Published evaluations, however, "
        "report mixed findings: some observe significant delay reductions, while others find simple multi-path heuristics (ECMP) match "
        "or outperform Q-Routing without active learning. Furthermore, recovery dynamics under unannounced link failures have rarely "
        "been evaluated with formal confidence intervals across multiple benchmark topologies. This project addresses that gap with a "
        "controlled comparative simulation study under a unified evaluation protocol."
    )

    # =========================================================================
    # PAGE 2
    # =========================================================================
    doc.new_page()
    doc.draw_section_heading("3. Research Questions")
    doc.draw_bullet("RQ1:", "How much does each routing model's delivery latency and packet drop rate degrade across varying traffic loads (from light utilization to severe network saturation) compared to static shortest paths?")
    doc.draw_bullet("RQ2:", "Are distributed Q-Routing policies more or less robust than dynamic link-state recomputation and multi-path ECMP when sudden, unannounced link failures occur under identical traffic demands?")
    doc.draw_bullet("RQ3:", "Does systematic algorithmic tuning (exploration decay schedules, learning rate annealing, and queue loss penalties) stabilize policy convergence and reduce packet echo signaling overhead?")
    doc.draw_bullet("RQ4:", "Do the performance advantages and trade-offs hold across diverse network topologies (for example, symmetric Toy-6, Abilene, and GEANT) and scale-free power-law graphs?")

    doc.draw_section_heading("4. Research Objectives")
    doc.draw_numbered_item("1.", "Build a high-fidelity, discrete-event packet simulation testbed in SimPy supporting finite drop-tail buffers, serialization delays, and realistic propagation latency.")
    doc.draw_numbered_item("2.", "Formulate and implement distributed tabular Q-Routing alongside four systematic algorithmic variants (standard Bellman update, decaying exploration, learning rate decay, and loss penalties).")
    doc.draw_numbered_item("3.", "Implement industry-standard and academic baselines (Static Dijkstra, Equal-Cost Multi-Path, and Damped Dynamic Queue-Aware Dijkstra) within the identical simulation harness.")
    doc.draw_numbered_item("4.", "Evaluate all models under two core stress tests: systematic traffic load sweeps and unannounced single/multi-link cuts with identical random seed schedules.")
    doc.draw_numbered_item("5.", "Summarize which algorithmic enhancements and parameter configurations yield the optimal trade-off between latency reduction, packet loss, and control packet overhead.")

    doc.draw_section_heading(
        "5. Background and Related Work",
        "(starting point for the Literature Review)"
    )
    doc.draw_bullet(
        "Foundational Q-Routing.",
        "Boyan and Littman (1994) introduced the foundational Q-Routing algorithm, modeling packet forwarding as an online "
        "reinforcement learning task where routers learn expected packet delivery times through local, backward-propagated "
        "feedback from next-hop neighbors. Their initial results showed lower packet delays than static shortest-path "
        "routing under high loads on irregular grid topologies."
    )
    doc.draw_bullet(
        "Dual reinforcement routing.",
        "Choi and Yeung (1996) proposed Dual Reinforcement Q-Routing (PQ-Routing), which accelerates policy learning by "
        "updating Q-values in both forward and backward directions using piggybacked packet timestamps, reducing "
        "convergence latency at the expense of slightly larger packet header footprints."
    )

    # =========================================================================
    # PAGE 3
    # =========================================================================
    doc.new_page()
    doc.draw_bullet(
        "Confidence-based Q-Routing.",
        "Kumar and Miikkulainen (1999) developed CQ-Routing, incorporating confidence values (C-values) alongside "
        "Q-values to quantify the freshness and reliability of learned estimates, demonstrating superior exploration "
        "control when network traffic patterns abruptly shift."
    )
    doc.draw_bullet(
        "Route flapping in dynamic routing.",
        "Bertsekas and Gallager established the classic instability dilemma in dynamic shortest-path routing: when "
        "routers react synchronously to measured link loads, traffic shifts en masse to previously idle paths, "
        "creating persistent, damaging route oscillations. Dampening heuristics and hysteresis filters mitigate "
        "but do not completely eliminate this instability."
    )
    doc.draw_bullet(
        "Multi-path routing baselines.",
        "Modern carrier networks widely employ Equal-Cost Multi-Path (ECMP) to hash flows across parallel equal-length "
        "paths, mitigating bottleneck congestion without running active learning loops. Benchmarking RL algorithms against "
        "ECMP is essential to verify whether reinforcement learning provides real gains beyond simple load spreading."
    )
    doc.draw_bullet(
        "Multi-agent RL in networks.",
        "Recent literature explores both centralized Software-Defined Network (SDN) controllers using Deep Q-Networks (DQN) "
        "and decentralized multi-agent architectures. While deep models capture complex state representations, tabular "
        "multi-agent implementations remain highly attractive for line-rate router hardware due to sub-microsecond "
        "inference overhead and zero dependency on central controllers."
    )

    doc.draw_subheading("Research gap.")
    doc.draw_paragraph(
        "Prior studies evaluating reinforcement learning for packet routing have frequently suffered from critical "
        "methodological limitations: evaluations restricted to single synthetic topologies, lack of side-by-side "
        "comparisons with modern multi-path baselines (ECMP) under identical queue capacities, absence of unannounced "
        "link failure recovery benchmarks, and failure to account for control packet overhead. A unified, controlled "
        "simulation protocol evaluating tabular Q-Routing variants against static and dynamic baselines across multiple "
        "benchmark topologies with formal statistical significance testing represents a clear and necessary contribution."
    )

    doc.draw_section_heading("6. Network Topologies and Simulation Environment")
    doc.draw_bullet(
        "Discrete-event simulator (SimPy).",
        "A discrete-event packet-level simulator built using Python and SimPy. The simulator explicitly models Poisson "
        "packet arrivals, deterministic transmission serialization delay (size / bandwidth), link propagation delays, "
        "finite FIFO drop-tail buffers, and packet loss upon queue saturation."
    )
    doc.draw_bullet(
        "Benchmark topologies.",
        "Toy-6 (a 6-node symmetric benchmark with bottleneck links for convergence and sensitivity analysis); "
        "Abilene (an 11-node, 14-link production research backbone with heterogeneous link latencies); and "
        "GEANT (a 22-node, 36-link pan-European research network with rich multi-path connectivity)."
    )
    doc.draw_bullet(
        "Synthetic scale-free topologies.",
        "Barabási–Albert graphs (BA-15 and BA-30) generated via preferential attachment to test scalability and "
        "generalization on power-law degree distributions."
    )
    doc.draw_paragraph(
        "Traffic generation and preprocessing (proposed): Origin-destination traffic generated via independent Poisson "
        "processes with uniform traffic demand matrices. Load is parameterized by packet arrival rate lambda, swept "
        "systematically from low utilization (10%) to severe over-subscription (120%)."
    )

    # =========================================================================
    # PAGE 4
    # =========================================================================
    doc.new_page()
    doc.draw_section_heading("7. Methodology")
    doc.draw_subheading("Models and Routing Algorithms")
    doc.draw_bullet(
        "Baselines:",
        "Static Dijkstra (fixed propagation delay metrics); Equal-Cost Multi-Path (ECMP, flow spreading over ties); "
        "and Damped Dynamic Dijkstra (periodic global recomputation with exponential moving average damping)."
    )
    doc.draw_bullet(
        "Proposed Q-Routing variants:",
        "V0 (Baseline Q-Routing with standard Bellman updates); V1 (scheduled exploration decay transitioning to exploitation); "
        "V2 (learning rate annealing for asymptotic policy stability); V3 (Boltzmann/Softmax probabilistic exploration); "
        "and V4 (loss-penalized Q-Routing incorporating queue overflow penalties into echo feedback)."
    )

    doc.draw_subheading("System and Mathematical Formulation")
    doc.draw_paragraph(
        "State and action space: When a packet destined for node d arrives at node x, the agent selects next-hop "
        "neighbor y from adjacent neighbors N(x). The Q-value Q_x(y, d) represents node x's estimated total delivery "
        "latency to destination d via neighbor y."
    )
    doc.draw_paragraph(
        "Forwarding rule: With probability (1 - epsilon), node x selects greedy neighbor y* = argmin_{y in N(x)} Q_x(y, d). "
        "With probability epsilon, a random neighbor is selected for exploratory traffic probing."
    )
    doc.draw_paragraph(
        "Bellman feedback update: Upon receiving the packet, neighbor y transmits an echo feedback packet back to node x "
        "containing its local estimate t_est = min_{z in N(y)} Q_y(z, d). Node x updates its Q-table via:\n"
        "    Q_x(y, d) <-- Q_x(y, d) + alpha * [ (q_y + s_xy + t_est) - Q_x(y, d) ]\n"
        "where q_y is the queuing delay experienced at neighbor y, and s_xy is the link transmission latency."
    )

    doc.draw_subheading("Metrics")
    doc.draw_bullet(
        "Standard performance:",
        "Mean End-to-End Latency (ms), 95th Percentile Delay, Packet Loss Ratio (%), and Aggregate Throughput."
    )
    doc.draw_bullet(
        "Adaptability & robustness:",
        "Transient packet loss during unannounced link cuts, recovery duration (seconds), and post-failure steady-state delay."
    )
    doc.draw_bullet(
        "Overhead and statistical rigor:",
        "Control signaling bytes exchanged per successful packet delivery, Q-table drift, and multi-seed replication "
        "(N = 10 to N = 20) with 95% confidence intervals."
    )

    doc.draw_section_heading("8. Experimental Plan")
    doc.draw_numbered_item("1.", "Develop and validate the discrete-event simulator core against theoretical M/M/1 queue delay models.")
    doc.draw_numbered_item("2.", "Implement Static Dijkstra, ECMP, and Damped Dynamic Dijkstra benchmark routing engines.")
    doc.draw_numbered_item("3.", "Implement Distributed Q-Routing (V0) and design the parameter tuning protocol on validation seeds.")

    # =========================================================================
    # PAGE 5
    # =========================================================================
    doc.new_page()
    doc.draw_numbered_item("4.", "Implement advanced Q-Routing variants (V1 through V4) with exploration schedules and loss penalties.")
    doc.draw_numbered_item("5.", "Execute systematic Load-Sweep experiments across all topologies under fixed traffic matrices.")
    doc.draw_numbered_item("6.", "Execute Link-Failure experiments: inject unannounced link cuts during active traffic and measure recovery dynamics.")
    doc.draw_numbered_item("7.", "Conduct hyperparameter sensitivity sweeps (alpha, epsilon_0, discount factor gamma) and evaluate signaling overhead.")

    doc.draw_section_heading("9. Expected Contributions")
    doc.draw_bullet(
        "Open-source simulation benchmark.",
        "A controlled, reproducible simulation harness comparing decentralized reinforcement learning routing directly against "
        "industry-standard multi-path (ECMP) and dynamic shortest-path baselines."
    )
    doc.draw_bullet(
        "Quantitative operational regimes.",
        "Empirical identification of exact traffic regimes (e.g., light, moderate, saturated) where Q-Routing achieves measurable "
        "latency and packet loss reductions compared to classical algorithms."
    )
    doc.draw_bullet(
        "Failure recovery dynamics.",
        "Quantitative characterization of decentralized fault recovery and route rerouting speeds under sudden link failures "
        "without global routing table recomputation."
    )
    doc.draw_bullet(
        "Signaling overhead characterization.",
        "Comprehensive analysis of the trade-off between policy adaptability and control packet overhead, establishing practical "
        "guidelines for deploying reinforcement learning in line-rate networking hardware."
    )
    doc.draw_paragraph(
        "A finding that Q-Routing matches or underperforms ECMP under certain topologies or traffic matrices is still a "
        "valid and useful scientific result, providing clear boundaries for RL applicability in computer networks."
    )

    doc.draw_section_heading("10. Risks and Mitigations")
    doc.draw_bullet(
        "Simulation runtime and scale.",
        "Fine-grained packet-level simulation at heavy loads is compute-intensive. Mitigation: parallelize replicate seeds "
        "across multi-core CPU workers using SimPy batch execution."
    )
    doc.draw_bullet(
        "State space and memory limits.",
        "Q-table memory scales as O(|N| * |V|). Mitigation: focus on realistic carrier backbone sizes (10 to 30 nodes) "
        "where tabular tables easily fit within fast router SRAM/L3 cache."
    )
    doc.draw_bullet(
        "Transient forwarding loops.",
        "Asynchronous local updates can temporarily cause ping-pong loops. Mitigation: enforce packet Time-To-Live (TTL) "
        "limits and penalize looping trajectories in the update reward."
    )
    doc.draw_bullet(
        "Scope creep.",
        "Fix the number of topologies, baselines, and Q-Routing variants early; treat deep neural extensions (DQN/GNN) "
        "strictly as future work."
    )
    doc.draw_bullet(
        "Ethics and reproducibility.",
        "All experiments use public network topologies and synthetic traffic traces in an offline sandbox. No production "
        "network infrastructure or user communications are touched."
    )

    # =========================================================================
    # PAGE 6
    # =========================================================================
    doc.new_page()
    doc.draw_section_heading("11. Mapping to the Course Roadmap")
    doc.draw_bullet("Research topic and problem statement:", "Sections 1 to 4.")
    doc.draw_bullet("Literature review and foundational theory:", "Section 5.")
    doc.draw_bullet("Simulation architecture and algorithm formulation:", "Sections 6 and 7.")
    doc.draw_bullet("Experimental implementation and load/failure benchmarks:", "Section 8.")
    doc.draw_bullet("Results, statistical evaluation, and trade-off analysis:", "Sections 9 and 10.")
    doc.draw_bullet("Final paper and presentation:", "Introduction, Related Work, Methodology, Simulation Setup, Algorithms, Results, Discussion, Conclusion, and Future Work.")

    doc.draw_section_heading("12. Open Questions for the Instructor")
    doc.draw_bullet(
        "Comparative scope:",
        "Is the scope of evaluating tabular Q-Routing variants against Dijkstra and ECMP across 3-4 topologies sufficient "
        "for this course, or does the committee expect a Deep Q-Network (DQN) implementation?"
    )
    doc.draw_bullet(
        "Traffic matrices and topologies:",
        "Are there specific real-world traffic traces (e.g., SNDlib or Rocketfuel graphs) that the instructor strongly "
        "recommends including alongside Abilene and GEANT?"
    )
    doc.draw_bullet(
        "Formatting and deliverables:",
        "What are the formatting expectations (IEEE vs. ACM style), presentation duration, and grading criteria for the "
        "midterm research proposal defense?"
    )

    doc.draw_section_heading(
        "References (sources found while preparing this proposal;",
        "verify and cite properly in the final paper)"
    )
    doc.draw_reference(
        "[1]",
        "J. A. Boyan and M. L. Littman, 'Packet routing in dynamically changing networks: A reinforcement learning approach,' "
        "in Advances in Neural Information Processing Systems (NeurIPS), vol. 6, pp. 671–678, 1994. https://proceedings.neurips.cc/paper/1993/file/a87ff679a2f3e71d9181a67b7542122c-Paper.pdf"
    )
    doc.draw_reference(
        "[2]",
        "S. P. M. Choi and D. Y. Yeung, 'Predictive Q-routing: A memory-based reinforcement learning approach to network routing,' "
        "in Advances in Neural Information Processing Systems (NeurIPS), vol. 8, pp. 761–767, 1996. https://proceedings.neurips.cc/paper/1995/file/34173cb38f07f89ddbebc2ac9128303f-Paper.pdf"
    )
    doc.draw_reference(
        "[3]",
        "S. Kumar and R. Miikkulainen, 'Confidence-based dual reinforcement Q-routing: An adaptive online network routing algorithm,' "
        "in Proc. Genetic and Evolutionary Computation Conference (GECCO), pp. 1014–1021, 1999."
    )
    doc.draw_reference(
        "[4]",
        "D. Bertsekas and R. Gallager, Data Networks, 2nd ed. Upper Saddle River, NJ: Prentice-Hall, 1992 (Chapter 5: Routing in Data Networks)."
    )
    doc.draw_reference(
        "[5]",
        "C. Hopps, 'Analysis of an Equal-Cost Multi-Path Algorithm,' IETF RFC 2992, Nov. 2000. https://datatracker.ietf.org/doc/html/rfc2992"
    )
    doc.draw_reference(
        "[6]",
        "A. Valadarsky, M. Dinitz, and M. Schapira, 'Learning to route with deep reinforcement learning,' in Proc. ACM SIGCOMM Workshop on Big Data, Machine Learning, and Artificial Intelligence for Data Communication Networks, 2017. https://doi.org/10.1145/3098593.3098599"
    )
    doc.draw_reference(
        "[7]",
        "V. Mnih et al., 'Human-level control through deep reinforcement learning,' Nature, vol. 518, no. 7540, pp. 529–533, 2015. https://www.nature.com/articles/nature14236"
    )

    doc.close()


if __name__ == "__main__":
    build_proposal()
