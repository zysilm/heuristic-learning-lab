Write a short program from scratch that makes the Dex5-S catch a randomly dropped pen and keep it spinning for a full minute. Run experiments and iterate to achieve the highest success rate you can.

Read TASK.md first and follow its restrictions strictly. Do not use neural networks, gradient descent, external rewards, external data, demonstrations, or reference solutions for learning, search, or control. Learn exclusively from your own interactions with the supplied physics simulator. Use only research materials in the current experiment directory. Do not consult task materials in other directories, other conversations, shared memory, the internet, or previous results. Do not delegate or call other models. Record and report any accidental exposure to outside information. You choose the method.

Use arena.py for batched physics simulation. You can reset the environment, read the camera, issue commands, and analyze your own trajectories. No sample actions or rewards are provided. Record development results, elapsed time, interaction counts, and source code.

An independent judge runs the official test. Choose your submission before testing, deliver it in freeze/nominal/ using the interface in TASK.md, and list the SHA-256 digest of each file. Do not read the judge's files or request feedback from the test set. Report in English.

Check for genuine rotation from the start. Once you have an initial solution, carry out the following comparisons and improvements.

Verify visually that the pen keeps making full revolutions. Choose any plane, direction, and finger technique. Track both ends of the pen and report the number of complete revolutions and whether the pen is still spinning in the final seconds. Small oscillations can also accumulate cross-product area, so keep aiming for genuine spinning. The official scoring rules in TASK.md remain unchanged.

Keep the current solution and explore simpler ways to spin faster. Aim for two visible revolutions in 5 to 10 seconds at normal playback speed. Compare the old and new solutions on the same fresh batch of random drops you generate. Measure actual spin speed, full-minute success rate, and total program size in bytes. Select the primary version before the official blind test. All previous restrictions still apply.
