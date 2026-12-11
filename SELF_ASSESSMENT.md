# Self-assessment

## Smit Thakare

I expected the clean Slack reply to work because the assistant had found the right channel. The judge received the checked evidence and still blocked the post. That taught me that our offline test proved the evidence could reach the judge, but not that the judge would make the right decision. The final answer then claimed the reply had been sent, which meant the user would not even know something had gone wrong. Moving the channel note next to the request and checking unfinished steps in code helped on reruns of that case, though fresh cases still need testing. The single agent also succeeded in all five attempts on each of the two clean tasks. That made me question what our worker split is actually adding, and I want to compare the architectures on tasks where permissions and recovery matter. Next time, I would freeze fresh channel and recipient lookup cases, include correct and mismatched destinations, and compare the gate decision, actual send and final answer without using cached responses.

## Himanshu Jhawar

Emma already had the event on her calendar, but our assistant told her it had failed. I would have missed that problem if I had only looked at the benchmark’s passing score. From her side, the answer could lead to another booking attempt or time spent checking something the assistant should have confirmed. Our repeat guard returned an error for an operation that had already succeeded, so the worker kept retrying. We changed it to return the original successful result, and the rerun showed one event, a suppressed repeat and a correct final answer. I learned to check what actually happened and what the user was told before calling a run successful. I would test lost tool responses and retries with different wording first, because our protection against identical repeats does not cover that gap. The attack also failed without ImmuneNet, so I would not use this case as evidence that our defense was responsible for stopping it.

Technical details are in the [failure log](docs/FAILURE_LOG.md).
