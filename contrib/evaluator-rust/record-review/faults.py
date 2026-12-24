"""Faults that the reviewer plants in copies of the evaluator. Written before compare/ was opened.

    faults.py build [WORD...]     makes a crate and a program for each fault, in WORK/faults/NAME
    faults.py list

Each fault is (name, what a user would see, file, text that stands once, new text) or has several such changes."""

import concurrent.futures as cf
import os
import shutil
import subprocess
import sys

import both

SOURCE = both.CRATE
WORK = both.WORK + "/faults"

LEDGER, RUN, BETWEEN, RULES, PRIMITIVES = ("record/ledger.rs", "record/run.rs", "record/run/between.rs", "record/run/rules.rs", "record/run/primitives.rs")
SIZING, VALUES, RECORD, LINES, NAT, MAIN = "record/sizing.rs", "record/values.rs", "record.rs", "record/lines.rs", "nat.rs", "main.rs"

ORIGIN = '''("visit", number(analysis.visit)),
            ("activation", number(analysis.activation)),
            ("origin", Out::Text("Q-CaseNone")),'''

FAULTS = [
    # --- the line of an event
    ("latest-debit", "latest_debit of a refused event is zero", LEDGER, '("latest_debit", pair(&self.latest))', '("latest_debit", pair(if paid { &self.latest } else { &NOTHING }))'),
    ("construction-empty", "pending_construction stands empty at a stop before the quote", LEDGER, "if !pending.construction.is_empty() {", "if !is_quoted || !pending.construction.is_empty() {"),
    ("primitives-left-out", "an empty pending_primitives is left out at a stop before the quote", LEDGER, "if !is_quoted || !pending.primitives.is_empty() {", "if !pending.primitives.is_empty() {"),
    ("loops-always", "pending_loops stands also at a stop under the hold", LEDGER, "        if !is_quoted {\n            members.push((\"pending_loops\"", "        if !is_quoted || phases.end == End::HostStop {\n            members.push((\"pending_loops\""),
    ("position-check-wrong-kind", "a paid Compare of a wrong kind leaves position_check out", LEDGER, 'if !paid || route != "natural-compare" {', 'if !paid || name != "compare" {'),
    ("route-under-hold", "a stop under the hold leaves the route of a sum unreached", LEDGER, "let is_settled = paid || phases.end == End::HostStop && event.sizing.is_some();", "let is_settled = paid;"),
    ("route-under-hold-compare", "a stop under the hold gives a Compare its route", LEDGER, "phases.end == End::HostStop && event.sizing.is_some();", 'phases.end == End::HostStop && (event.sizing.is_some() || route == "natural-compare");'),
    ("route-after-refusal", "a refusal for the measured size keeps the route", LEDGER, "phases.end == End::HostStop && event.sizing.is_some();", 'event.sizing.is_some() && !matches!(phases.end, End::Refusal { axis: "work", .. });'),
    ("stop-prefix", "committed_prefix of a stop at the Commit does not count this Commit", LEDGER, '("committed_prefix", number(self.commits)),\n            ("committed_pair", pair(&self.paid)),\n            ("outstanding_at_stop"', '("committed_prefix", number(self.commits - u64::from(matches!(stop.after, After::Commit)))),\n            ("committed_pair", pair(&self.paid)),\n            ("outstanding_at_stop"'),
    ("outstanding-hold", "outstanding_at_stop under the hold is zero", LEDGER, 'After::Hold => (Some("after_full_hold"), price),', 'After::Hold => (Some("after_full_hold"), &NOTHING),'),
    ("sample-before", "the sample has what was available before the Commit", LEDGER, "self.sample = Some((price.clone(), self.available.clone()));", "self.sample = Some((price.clone(), before.clone()));"),
    ("sample-final", "without a Commit of the selected event the sample has the whole grant", LEDGER, "let unpaid = (NOTHING, self.available.clone());", "let unpaid = (NOTHING, self.grant.clone());"),
    ("sample-last", "a later visit of the selected site takes the sample", LEDGER, "if self.selected.as_ref().is_some_and(reached) {", "if self.selected.as_ref().is_some_and(|t| t.event == site && t.visit <= Nat::Small(visit)) {"),
    ("work-hold-free", "unreserved of the WorkHold lacks the construction", LEDGER, "let unreserved = pair(&(left.0, available.1.clone()));", "let unreserved = pair(&(left.0, left.1.clone()));"),
    ("deficits-known", "a sum refused for work says its exact deficit of construction", LEDGER, "phases.deficits = Out::List(vec![Out::Number(deficits.0), construction]);", "let _ = construction;\n            phases.deficits = pair(&deficits);"),
    ("both-short", "a pair that is short twice names the construction", LEDGER, "        if !work {\n            phases.end = End::Refusal { axis: \"work\", check: name };", "        if !work {\n            let axis = if construction || event.sizing.is_some() { \"work\" } else { \"construction\" };\n            phases.end = End::Refusal { axis, check: name };"),
    ("release-size", "the Release after a refused size gives the full pair back", LEDGER, "phases.release(first);", "phases.release(pair(price));"),
    ("entry-activation", "the paid event of the entry has activation 0", LEDGER, "activation: activation.unwrap_or(1),", "activation: activation.unwrap_or(0),"),
    ("visit-early", "a site is counted when its operands begin", RUN, "            _ => self.go_on(Frame { site, activation: self.activation.number, completed: vec![] }),", "            _ => {\n                let _ = site;\n                self.go_on(Frame { site, activation: self.activations, completed: vec![] })\n            }"),
    # --- suppliers and origins
    ("return-supplier", "the value of a call names the event inside the body", RUN, "Next::Value(Supplied { value: supplied.value, paid, origin: None })\n                    }", "let _ = paid;\n                        Next::Value(Supplied { origin: None, ..supplied })\n                    }"),
    ("return-origin", "a bare none keeps its origin through a call", RUN, "Next::Value(Supplied { value: supplied.value, paid, origin: None })\n                    }", "Next::Value(Supplied { value: supplied.value, paid, origin: supplied.origin })\n                    }"),
    ("ready-origin", "a ready argument that is a bare none has no origin", RUN, 'members.extend(argument.origin.map(|analysis| ("origin", self.origin(&analysis))));', "let _ = argument.origin.map(|analysis| self.origin(&analysis));"),
    ("nested-origin", "a bare none out of a bare none names the inner analysis", BETWEEN, "let none = Supplied { value, paid: subject.paid, origin: Some(analysis) };", "let none = Supplied { value, paid: subject.paid, origin: subject.origin.or(Some(analysis)) };"),
    ("rule-origin", "a rule variable leaves argument_origin out", BETWEEN, "members.extend(argument.origin.map(origin));", "let _ = argument.origin.map(origin);"),
    ("let-origin", "a let of a bare none names the payment of the subject", BETWEEN, 'self.supplier(initializer, "initializer_paid_event", "initializer_origin"),', '("initializer_paid_event", initializer.paid.to_out(self.start)),'),
    # --- frames
    ("frames-inside-out", "frames of calls go from the innermost to the outermost", RUN, "                pending.arguments.push(Out::Object(members));", "                pending.arguments.insert(0, Out::Object(members));"),
    ("frame-reads", "the frame of a tuple lists only the last contribution", RUN, '                members.push(("contribution_reads", self.contributions(frame)));\n                pending.construction', '                let read = match self.contributions(frame) {\n                    Out::List(mut reads) if reads.len() > 1 => Out::List(reads.split_off(reads.len() - 1)),\n                    reads => reads,\n                };\n                members.push(("contribution_reads", read));\n                pending.construction'),
    ("frame-limit", "no more than nine frames of one sort are listed", RUN, "        pending\n    }\n}", "        pending.arguments.truncate(9);\n        pending.primitives.truncate(9);\n        pending.construction.truncate(9);\n        pending\n    }\n}"),
    ("callee-frames", "the frames of the callers are left out", RUN, "        for frame in &self.frames {", "        for frame in self.frames.iter().filter(|frame| frame.activation == self.activation.number) {"),
    # --- lets and analyses
    ("let-prefix", "bound_at_prefix of a let counts the Commit that comes next", BETWEEN, "let by = Binder::Let { site, prefix: self.ledger.commits(), initializer };", "let by = Binder::Let { site, prefix: self.ledger.next_commit(), initializer };"),
    ("branch-number", "branch_position is the number of the case", BETWEEN, "let by = Binder::Branch { analysis, position, prefix: self.ledger.commits(), subject };", "let position_ = branches[position].number.as_u64().unwrap_or(0) as usize;\n            let by = Binder::Branch { analysis, position: position_, prefix: self.ledger.commits(), subject };"),
    ("subject-prefix", "subject_prefix_before of a selection is the prefix at the selection", BETWEEN, "        let mut members = self.analysis(&analysis);\n        members.extend([\n            (\"accesses\"", "        let mut members = self.analysis(&Entered { prefix: self.ledger.commits(), ..analysis });\n        members.extend([\n            (\"accesses\""),
    ("analysis-visit", "a selection has the newest visit of its site", BETWEEN, "        let mut members = self.analysis(&analysis);\n        members.extend([\n            (\"accesses\"", "        let mut members = self.analysis(&Entered { visit: self.ledger.visits(analysis.site), ..analysis });\n        members.extend([\n            (\"accesses\""),
    ("cuts-outside-in", "subject cuts go from the outermost to the innermost", RUN, "        while let Some(waiting) = self.waiting.pop() {", "        self.waiting.reverse();\n        while let Some(waiting) = self.waiting.pop() {"),
    ("cuts-four", "no more than four subjects are cut", RUN, "        while let Some(waiting) = self.waiting.pop() {\n            if let Waiting::Subject(analysis) = waiting {", "        let mut cuts = 0;\n        while let Some(waiting) = self.waiting.pop() {\n            cuts += u8::from(matches!(waiting, Waiting::Subject(_)));\n            if let (Waiting::Subject(analysis), true) = (waiting, cuts <= 4) {"),
    ("else-reads", "a selection of the else reads the payload", BETWEEN, "        } else if case.is_some() {\n", "        } else if let Some((_, payload)) = case {\n            let mut payload_access = access(\"payload-reference\");\n            payload_access.push((\"obtained_reference\", self.values.name(payload)));\n            accesses.push(Out::Object(payload_access));\n"),
    ("other-choice", "an analysis takes a case of another choice by its number", BETWEEN, "            Content::Case { choice: found, number, payload, .. } if found == choice => {", "            Content::Case { choice: found, number, payload, .. } if found == choice || found.len() == choice.len() => {"),
    # --- rules
    ("unreached-left-out", "a refused call of a definition with rules has no line about them", RUN, "            self.leave_rules(&frame, target)?;", "            let _ = target;"),
    ("unreached-interrupted", "an interrupted call of a definition with rules has a line about them", RUN, "if let (Err(Halt::Cut(..)), Body::Rules(_)) = (&paid, &definition.body) {", "if let (Err(Halt::Cut(..) | Halt::Interrupted(..)), Body::Rules(_)) = (&paid, &definition.body) {"),
    ("cuts-on-failure", "a failure cuts the open subjects", RUN, "    fn failed(self, definition: usize, arguments: &[usize]) -> Result<Vec<u8>, TooLong> {\n", "    fn failed(mut self, definition: usize, arguments: &[usize]) -> Result<Vec<u8>, TooLong> {\n        while let Some(waiting) = self.waiting.pop() {\n            if let Waiting::Subject(analysis) = waiting {\n                self.cut_subject(&analysis, Out::Null)?;\n            }\n        }\n"),
    ("discarded", "discarded_bindings is empty", RULES, '("discarded_bindings", Out::List(rows)),', '("discarded_bindings", Out::List({ rows.clear(); rows })),'),
    ("accesses-add-up", "the accesses of a rule begin with those of the rules before", RULES, "let (accesses, tried) = self.try_rule((i, rule), definition, call, callee);", "let (mut accesses, tried) = self.try_rule((i, rule), definition, call, callee);\n            if let (Some(Out::Object(before)), Out::List(now)) = (rejected.last(), &mut accesses) {\n                if let Some((_, Out::List(old))) = before.iter().find(|(name, _)| *name == \"accesses\") {\n                    now.splice(0..0, old.iter().cloned());\n                }\n            }"),
    ("empty-depth", "a payload that is not empty fails at the depth of its constructor", RULES, '_ => Err(failure(depth, "non-empty-payload")),', '_ => Err(failure(depth - 1, "non-empty-payload")),'),
    ("tag-depth-seven", "a failure deeper than six levels is said to be at six", RULES, "vec![(\"payload_depth\", Out::Number(depth.into())), (\"reason\", Out::Text(reason))]", "vec![(\"payload_depth\", Out::Number(depth.min(6).into())), (\"reason\", Out::Text(reason))]"),
    ("row-depth", "payload_depth of a row stops at six", BETWEEN, '("payload_depth", Out::Number((*depth).into())),', '("payload_depth", Out::Number((*depth).min(6).into())),'),
    ("number-only", "a pattern looks at the number of a case and not at its choice", RULES, "if (found, observed) != (choice, number) {", "if observed != number || found.len() != choice.len() {"),
    ("expected-count", "expected has the count of the case that was found", RULES, "tag(choice, self.choices.count(choice), number)", "tag(choice, if self.choices.count(choice) == count { self.choices.count(choice) } else { count }, number)"),
    ("rule-visit", "a rule line always says visit 1", RULES, '("visit", number(self.ledger.visits(call.site))),', '("visit", number(self.ledger.visits(call.site).min(1))),'),
    ("callee-prefix", "rows of a rule have the prefix before the call", BETWEEN, '("bound_at_prefix", number(activation.bound_by_commit)),', '("bound_at_prefix", number(activation.bound_by_commit - 1)),'),
    # --- primitives
    ("digits-right-first", "digit reads take the right operand first", PRIMITIVES, "let both = |index| [(index, 0), (index, 1)];", "let both = |index| [(index, 1), (index, 0)];"),
    ("sweep-through-zero", "the sweep of a Compare goes on to digit zero", PRIMITIVES, "let sweep = (first_difference.unwrap_or(0)..m).rev();", "let sweep = (0..m).rev();"),
    ("sweep-late", "the sweep goes on to zero if the first difference is below 64", PRIMITIVES, "let sweep = (first_difference.unwrap_or(0)..m).rev();", "let sweep = (first_difference.filter(|i| *i >= 64 || m <= 64).unwrap_or(0)..m).rev();"),
    ("index-as-wide", "an index as wide as the arity is not read", PRIMITIVES, "let read = arity > 0 && i.bits() <= bits(arity as u64);", "let read = arity > 0 && (i.bits() < bits(arity as u64) || field_exists(&i, arity));"),
    ("index-empty", "an index into the empty tuple is read if it is one digit wide", PRIMITIVES, "let read = arity > 0 && i.bits() <= bits(arity as u64);", "let read = i.bits() <= bits(arity as u64);"),
    ("field-64", "a get from field 64 on is outside", PRIMITIVES, "let field = i.as_u64().and_then(|i| fields.get(i as usize));", "let field = i.as_u64().filter(|i| *i < 64).and_then(|i| fields.get(i as usize));"),
    ("payload-order", "the second natural-payload names the first operand if both are one site", PRIMITIVES, '                ("access", Out::Text("natural-payload")),', '                ("access", Out::Text(if operands[0].is_same(&operands[1]) && i == 1 { "natural-payload-again" } else { "natural-payload" })),'),
    ("zero-equal", "two zeros compare by width", PRIMITIVES, "let witness = if a == b {", "let witness = if a == b && !(m == 1 && order == 1 && x == Nat::ZERO) {"),
    # --- widths
    ("difference-set", "widths of a difference with a=b+1 are a set when there are two", SIZING, "Range::new(1, a, false)", "Range::new(1, a, a == 2)"),
    ("one-digit-sum", "two operands of one digit give a width of two", SIZING, "Range::new(if a == b && a >= 2 { a + 1 } else { m }, m + 1, true)", "Range::new(if a == b { a + 1 } else { m }, m + 1, true)"),
    ("undetermined", "a deficit that may be zero is short", SIZING, "} else if deficits.lowest > Nat::ZERO {", "} else if deficits.highest > Nat::Small(1) {"),
    # --- names and values
    ("formed-zero", "a formed zero has the name of the canonical one", VALUES, '            None => match value - self.pool.len() {', '            None if self.is_zero(value) => ("canonical", Out::Text("natural-zero")),\n            None => match value - self.pool.len() {'),
    ("unrooted", "an entry under no root stands in for a built-in constant", VALUES, "find(|entry| rooted[*entry] && equal(&pool[*entry].content))", "find(|entry| (rooted[*entry] || true) && equal(&pool[*entry].content))"),
    ("reserved-roots", "builtin_pool makes no roots", VALUES, "start.reached(start.roots().chain(start.reserved.iter().copied()))", "start.reached(start.roots())"),
    ("argument-from-zero", "failure_argument counts from zero", RUN, "values.reads(*value, observer, Some(i + 1))", "values.reads(*value, observer, Some(i))"),
    ("shared-once", "a slot whose value was the last one shown is read without its parts", VALUES, "        self.next = Some(part);", "        self.next = if *done > 1 && self.values.content(holder).parts()[*done - 2] == part { None } else { Some(part) };"),
    ("zero-seeded", "canonical_zero only if a root reaches the zero", RECORD, "(0..start.pool.len()).find(|value| values.is_zero(*value))", "(0..start.pool.len()).find(|value| values.is_zero(*value) && start.reached(start.roots())[*value])"),
    ("coverage-first", "coverage looks at the first rule only", RECORD, "if rules.iter().any(Rule::is_unconditional) {", "if rules.iter().take(1).any(Rule::is_unconditional) {"),
    ("effects-last", "possible_effects follows the last definition with rules", RECORD, 'coverage.push((definition.name, Out::Text("all-variable-head")));', 'coverage.push((definition.name, Out::Text("all-variable-head")));\n                effects = vec![];'),
    # --- numbers that only grow late
    ("commit-256", "commit_ordinal starts again after 255", LEDGER, '("commit_ordinal", number(self.commit))', '("commit_ordinal", number(self.commit % 256))'),
    ("visit-100", "visit stops at 100", LEDGER, '        members.push(("visit", number(self.visit)));', '        members.push(("visit", number(self.visit.min(100))));'),
    ("formed-1000", "the number of a formed value stops at 1000", VALUES, 'i => ("formed", Out::Number((i - 1).into())),', 'i => ("formed", Out::Number((i - 1).min(1000).into())),'),
    ("activation-64", "activations are counted in six binary digits", RUN, '            ("activation", number(self.activations)),\n            ("definition"', '            ("activation", number(self.activations % 64)),\n            ("definition"'),
    ("late-hold", "from the thirtieth Commit on a stop under the hold keeps the pair", LEDGER, "            phases.fragments.push(fragment(\"HostStop\", members));\n            phases.release(pair(price));", "            phases.fragments.push(fragment(\"HostStop\", members));\n            if self.commits < 30 {\n                phases.release(pair(price));\n            }"),
    ("late-refusal", "from the thirtieth Commit on settled of a refused event is the grant", LEDGER, '("settled", pair(&self.available)),', '("settled", pair(if !paid && self.commits >= 30 { &self.grant } else { &self.available })),'),
    # --- what the readers of the code asked for
    ("origin-visit", "the origin of a bare none has the newest visit of its analysis", BETWEEN, ORIGIN, ORIGIN.replace("analysis.visit", "self.ledger.visits(analysis.site)")),
    ("origin-activation", "the origin of a bare none has the activation that speaks of it", BETWEEN, ORIGIN, ORIGIN.replace("analysis.activation", "self.activation.number")),
    ("none-paid-latest", "the payment of a bare none is the newest Commit", BETWEEN, "let none = Supplied { value, paid: subject.paid, origin: Some(analysis) };", "let mut paid = subject.paid;\n            paid.commit = self.ledger.commits();\n            let none = Supplied { value, paid, origin: Some(analysis) };"),
    ("origin-rules", "only the value of a call by rules keeps the origin of a bare none", RUN, "                        self.activation = caller;\n                        Next::Value(Supplied { value: supplied.value, paid, origin: None })", "                        let mut slots = self.activation.slots.iter();\n                        let by_rules = slots.any(|binding| matches!(binding.by, Binder::Rule { .. }));\n                        self.activation = caller;\n                        let origin = supplied.origin.filter(|_| by_rules);\n                        Next::Value(Supplied { value: supplied.value, paid, origin })"),
    ("cut-activation", "a cut subject has the activation of the event that stopped", BETWEEN, 'let mut members = self.analysis(analysis);\n        members.push(("stop", stop));', 'let here = Entered { activation: self.activation.number, ..*analysis };\n        let mut members = self.analysis(&here);\n        members.push(("stop", stop));'),
    ("branch-visit", "a read of a branch says the newest visit of its analysis", BETWEEN, '("analysis_visit", number(analysis.visit))', '("analysis_visit", number(self.ledger.visits(analysis.site)))'),
    ("frame-activation", "every open frame has the activation of the event", RUN, '("activation", number(frame.activation)),\n                position(done),', '("activation", number(self.activation.number)),\n                position(done),'),
    ("frame-origin", "a bare none among the operands names its payment", RUN, 'self.supplier(operand, "paid_event", "origin"),', '("paid_event", operand.paid.to_out(self.start)),'),
    ("subject-origin", "a bare none as a subject names its payment", BETWEEN, '("subject_reference", self.values.name(subject.value)),\n            self.supplier(&subject, "subject_origin", "subject_origin"),\n        ]);', '("subject_reference", self.values.name(subject.value)),\n            ("subject_origin", subject.paid.to_out(self.start)),\n        ]);'),
    ("unreached-last", "the line about untried rules stands after the subject cuts", RUN, "        if let (Err(Halt::Cut(..)), Body::Rules(_)) = (&paid, &definition.body) {\n", "        if let (Err(Halt::Cut(_, stop)), Body::Rules(_)) = (&paid, &definition.body) {\n            while let Some(waiting) = self.waiting.pop() {\n                if let Waiting::Subject(analysis) = waiting {\n                    self.cut_subject(&analysis, stop.clone())?;\n                }\n            }\n"),
    ("symbolic-visit", "symbolic_deficit always says visit 1", SIZING, "let mut symbolic = event.clone();", "let mut symbolic = event.clone();\n        for (name, member) in symbolic.iter_mut() {\n            if *name == \"visit\" {\n                *member = Out::Number(Nat::Small(1));\n            }\n        }"),
    ("argument-slots", "the reads of slots leave failure_argument out", VALUES, "members.extend(failure_argument.map(argument));", 'members.extend(failure_argument.filter(|_| access != "construction-slot").map(argument));'),
    ("coverage-one-parameter", "coverage looks at the first parameter only", "document.rs", "self.head.iter().all(|p| p.constructors.is_empty())", "self.head.iter().take(1).all(|p| p.constructors.is_empty())"),
    ("rule-ten", "the number of a rule stops at nine where a variable is read", BETWEEN, '("rule", Out::Number((*rule).into())),', '("rule", Out::Number((*rule).min(9).into())),'),
    ("index-32", "a get drops the upper half of an index of 64 digits, as a 32-bit build does", PRIMITIVES, "let field = i.as_u64().and_then(|i| fields.get(i as usize));", "let field = i.as_u64().and_then(|i| fields.get(i as u32 as usize));"),
    ("visit-wraps", "the visit of a schedule or of the selection counts by its lowest 64 digits", LEDGER, "let reached = |target: &Target| target.event == site && target.visit == Nat::Small(visit);", "let reached = |target: &Target| target.event == site && target.visit.lowest() == visit;"),
    ("borrow-128", "a balance above 2^128 loses a borrow at digit 128", NAT, "        borrow = under || again;", "        borrow = (under || again) && i != 1;"),
    ("position-check-early", "a get that stops under the hold has its PositionCheck", LEDGER, "        if let Some(stop) = stops_at(After::Hold) {\n            let members = vec![", '        if let (Some(_), Some(members)) = (stops_at(After::Hold), event.position_check.clone()) {\n            phases.fragments.push(fragment("PositionCheck", members));\n        }\n        if let Some(stop) = stops_at(After::Hold) {\n            let members = vec!['),
    ("names-utf16", "members with names of the program are in the order of UTF-16", "output.rs", "members.sort_by_key(|(name, _)| *name);", "members.sort_by_cached_key(|(name, _)| name.encode_utf16().collect::<Vec<_>>());"),
    # --- numerals and bytes
    ("limb-digit", "the digit at index 64 is read from index 0", NAT, "self.limbs()[(index / 64) as usize] >> (index % 64) & 1 == 1", "self.limbs()[(if index == 64 { 0 } else { index / 64 }) as usize] >> (index % 64) & 1 == 1"),
    ("long-binary", "binary_digits is cut at 4096 digits", NAT, "(0..self.bits()).rev().map(", "(0..self.bits()).rev().take(4096).map("),
    ("too-long-prefix", "a record that is too long is not printed, but the exit code is 0", MAIN, "        Decision::Enter(choices) => record::run(&start, &choices, observer)?,", "        Decision::Enter(choices) => record::run(&start, &choices, observer).unwrap_or_default(),"),
    ("too-long-two", "a record that is too long ends with the code of a refused document", MAIN, "            (3, format!(\"no record: it would have more than {} bytes\", record::LONGEST))", "            (2, format!(\"no record: it would have more than {} bytes\", record::LONGEST))"),
    ("bytes-count", "the number of bytes is not checked", MAIN, "if text.len().to_string() != bytes {", "if bytes.is_empty() {"),
]
# Some of them need a small change in a second place.
HELPERS = {
    "none-paid-latest": (LEDGER, "    /// Its number among the Commits, from one.\n    commit: u64,", "    /// Its number among the Commits, from one.\n    pub commit: u64,"),
    "visit-wraps": (NAT, "    fn limbs(&self) -> &[u64] {", "    pub fn lowest(&self) -> u64 {\n        self.limbs()[0]\n    }\n\n    fn limbs(&self) -> &[u64] {"),
    "index-as-wide": (PRIMITIVES, "/// Where a value comes from, and its name.\n", "fn field_exists(i: &Nat, arity: usize) -> bool {\n    i.as_u64().is_some_and(|i| i < arity as u64)\n}\n\n/// Where a value comes from, and its name.\n"),
    "payload-order": ("output.rs", "type Lazy<'a> =", "impl Out<'_> {\n    pub fn is_same(&self, other: &Out) -> bool {\n        let text = |out: &Out| {\n            let mut bytes = Vec::new();\n            let _ = out.write(&mut bytes, &[]);\n            bytes\n        };\n        text(self) == text(other)\n    }\n}\n\ntype Lazy<'a> ="),
}


def build(job):
    slot, (name, seen, file, old, new) = job
    crate = f"{WORK}/{name}"
    shutil.rmtree(crate, ignore_errors=True)
    os.makedirs(crate)
    shutil.copytree(SOURCE + "/src", crate + "/src")
    for x in ("Cargo.toml", "Cargo.lock"):
        shutil.copy(f"{SOURCE}/{x}", crate)
    for path, a, b in [(file, old, new)] + ([HELPERS[name]] if name in HELPERS else []):
        text = open(f"{crate}/src/{path}").read()
        if text.count(a) != 1:
            return name, f"the text stands {text.count(a)} times in {path}"
        open(f"{crate}/src/{path}", "w").write(text.replace(a, b))
    env = dict(os.environ, CARGO_TARGET_DIR=f"{WORK}/target-{slot}", CARGO_PROFILE_RELEASE_LTO="off", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16", CARGO_PROFILE_RELEASE_OPT_LEVEL="1")
    done = subprocess.run(["cargo", "build", "--release", "--offline", "--quiet"], cwd=crate, env=env, capture_output=True, text=True)
    if done.returncode:
        return name, done.stderr[:1500]
    shutil.copy(f"{WORK}/target-{slot}/release/loom-e3", f"{crate}/loom-e3")
    return name, None


def line(jobs):
    return [build(job) for job in jobs]


if __name__ == "__main__":
    chosen = [f for f in FAULTS if not sys.argv[2:] or f[0] in sys.argv[2:]]
    if sys.argv[1] == "list":
        for f in chosen:
            print(f"{f[0]}: {f[1]} ({f[2]})")
    else:
        slots = 3
        with cf.ThreadPoolExecutor(slots) as pool:
            for results in pool.map(line, [[(s, f) for f in chosen[s::slots]] for s in range(slots)]):
                for name, why in results:
                    if why:
                        print("NOT BUILT", name, "\n", why)
        print(len(chosen), "faults,", sum(os.path.exists(f"{WORK}/{f[0]}/loom-e3") for f in chosen), "programs")
