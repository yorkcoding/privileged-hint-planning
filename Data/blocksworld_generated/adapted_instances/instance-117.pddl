(define (problem bw-rand-5)
(:domain blocksworld-4ops)
(:objects object_0 object_1 object_2 object_3 object_4 )
(:init
(handempty)
(ontable object_0)
(on object_3 object_0)
(clear object_3)
(ontable object_2)
(on object_1 object_2)
(clear object_1)
(ontable object_4)
(clear object_4)
)
(:goal
(and
(on object_4 object_0))
)
)
