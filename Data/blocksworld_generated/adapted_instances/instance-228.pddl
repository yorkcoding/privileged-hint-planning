(define (problem bw-rand-6)
(:domain blocksworld-4ops)
(:objects object_0 object_1 object_2 object_3 object_4 object_5 )
(:init
(handempty)
(ontable object_1)
(on object_2 object_1)
(on object_5 object_2)
(clear object_5)
(ontable object_3)
(on object_0 object_3)
(on object_4 object_0)
(clear object_4)
)
(:goal
(and
(on object_1 object_2))
)
)
